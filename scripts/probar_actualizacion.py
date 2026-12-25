import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

# ==========================================
# CONFIGURACION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PAGINA = "https://tctelevision.com/envivo/"
ARCHIVO = BASE_DIR / "IPTV MASTER1.m3u8"

CANAL_ID = "Tc Television HD.ec"
VIDEO_ID = "x7wijay"

TIEMPO_ESPERA_MS = 30000
HEADLESS = True
ACTUALIZAR_TODOS_DUPLICADOS = False


# ==========================================
# IDENTIFICAR EL M3U8 CORRECTO
# ==========================================

def es_m3u8_correcto(url: str) -> bool:
    datos = urlparse(url)
    consulta = parse_qs(datos.query)

    return (
        datos.scheme == "https"
        and datos.hostname == "cdndirector.dailymotion.com"
        and datos.path == f"/cdn/live/video/{VIDEO_ID}.m3u8"
        and bool(consulta.get("sec"))
    )


# ==========================================
# EXTRAER IDENTIFICADORES DE VIDEO
# ==========================================

def obtener_video_id(url: str) -> str | None:
    coincidencia = re.search(
        r"/(?:video|embed/video)/([a-zA-Z0-9]+)",
        url,
    )
    return coincidencia.group(1) if coincidencia else None


# ==========================================
# INSPECCIONAR REPRODUCTORES
# ==========================================

def inspeccionar_reproductores(pagina) -> set[str]:
    print("\nInspeccionando reproductores...")
    identificadores: set[str] = set()

    for frame in pagina.frames:
        try:
            url_frame = frame.url or ""
            if url_frame:
                print("[FRAME]", url_frame.split("?")[0])
                video_id = obtener_video_id(url_frame)
                if video_id:
                    identificadores.add(video_id)

            elementos = frame.evaluate(
                """
                () => Array.from(document.querySelectorAll("iframe, video, source"))
                    .map(el => el.currentSrc || el.src || el.getAttribute("src") || "")
                    .filter(Boolean)
                """
            )

            for url in elementos:
                print("[REPRODUCTOR]", url.split("?")[0])
                video_id = obtener_video_id(url)
                if video_id:
                    identificadores.add(video_id)
        except Exception:
            continue

    print("\nIdentificadores encontrados:", sorted(identificadores))
    return identificadores


# ==========================================
# EXTRAER M3U8
# ==========================================

def extraer_m3u8() -> str | None:
    enlaces: list[str] = []
    observados: set[str] = set()

    print("\nBuscando transmisión de TC Television...")

    with sync_playwright() as p:
        navegador = p.chromium.launch(
            headless=HEADLESS,
            args=["--autoplay-policy=no-user-gesture-required"],
        )

        contexto = navegador.new_context(
            viewport={"width": 1366, "height": 768},
            locale="es-EC",
            timezone_id="America/Guayaquil",
        )

        pagina = contexto.new_page()

        def registrar_url(url: str, origen: str, status: int | None = None) -> None:
            if ".m3u8" not in url.lower():
                return

            ruta = urlparse(url).path
            clave = f"{origen}:{ruta}:{status}"
            if clave not in observados:
                observados.add(clave)
                print(f"[M3U8 OBSERVADO {origen}]", ruta, status if status is not None else "")

            if not es_m3u8_correcto(url):
                return

            if status is not None and status >= 400:
                print("[HTTP ERROR]", status, ruta)
                return

            if url not in enlaces:
                enlaces.append(url)
                print("[M3U8 CORRECTO]", url)

        contexto.on("request", lambda req: registrar_url(req.url, "REQ"))
        contexto.on("response", lambda res: registrar_url(res.url, "RES", res.status))

        try:
            pagina.goto(
                PAGINA,
                wait_until="domcontentloaded",
                timeout=60000,
            )

            pagina.wait_for_timeout(4000)
            inspeccionar_reproductores(pagina)

            # Intentar iniciar reproductores HTML5 y pulsar controles visibles
            for frame in pagina.frames:
                try:
                    frame.evaluate(
                        """
                        () => {
                            document.querySelectorAll("video").forEach(video => {
                                video.muted = true;
                                video.play().catch(() => {});
                            });
                        }
                        """
                    )
                except Exception:
                    pass

                try:
                    frame.locator("button, [class*='play'], video").first.click(timeout=1500)
                except Exception:
                    pass

            transcurrido = 0
            paso = 1500
            while transcurrido < TIEMPO_ESPERA_MS:
                if enlaces:
                    break
                pagina.wait_for_timeout(paso)
                transcurrido += paso

            inspeccionar_reproductores(pagina)
        except Exception as error:
            print("Error al cargar la pagina:", str(error)[:200])
        finally:
            contexto.close()
            navegador.close()

    print("\nTotal de enlaces correctos:", len(enlaces))
    if enlaces:
        return enlaces[-1]

    print("\nNo se detecto el manifiesto de", VIDEO_ID)
    return None


# ==========================================
# ACTUALIZAR LISTA IPTV
# ==========================================

def actualizar_lista(nueva_url: str) -> bool:
    print("\nActualizando lista IPTV...")

    if not ARCHIVO.is_file():
        raise FileNotFoundError(f"No existe: {ARCHIVO}")

    contenido = ARCHIVO.read_text(encoding="utf-8")
    lineas = contenido.splitlines(keepends=True)

    patron = rf'tvg-id\s*=\s*["\']{re.escape(CANAL_ID)}["\']'
    coincidencias = [
        i
        for i, linea in enumerate(lineas)
        if linea.lstrip().startswith("#EXTINF:") and re.search(patron, linea, flags=re.IGNORECASE)
    ]

    print("Entradas del canal:", len(coincidencias))

    if not coincidencias:
        raise ValueError("No se encontro el canal en la lista.")

    if len(coincidencias) > 1 and not ACTUALIZAR_TODOS_DUPLICADOS:
        raise ValueError("El canal aparece mas de una vez.")

    cambios = 0
    for inicio in coincidencias:
        for i in range(inicio + 1, len(lineas)):
            texto = lineas[i].strip()

            if texto.startswith("#EXTINF:"):
                break

            if not texto or texto.startswith("#"):
                continue

            if texto == nueva_url:
                print("La URL ya esta actualizada en la linea", i + 1)
                break

            salto = "\r\n" if lineas[i].endswith("\r\n") else "\n"
            lineas[i] = nueva_url + salto
            cambios += 1

            print("\nACTUALIZACION REALIZADA")
            print("Canal:", CANAL_ID)
            print("Linea modificada:", i + 1)
            print("URL:", nueva_url)
            break

    if cambios == 0:
        return False

    temporal = ARCHIVO.with_suffix(ARCHIVO.suffix + ".tmp")
    temporal.write_text("".join(lineas), encoding="utf-8", newline="")
    temporal.replace(ARCHIVO)

    return True


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main() -> None:
    print("=" * 55)
    print("ACTUALIZADOR AUTOMATICO TC TELEVISION")
    print("=" * 55)

    nueva_url = extraer_m3u8()

    if nueva_url is None:
        print("\nNo se encontro la URL requerida.")
        print("Se conserva la URL anterior.")
        return

    print("\nURL seleccionada:", nueva_url)
    actualizar_lista(nueva_url)
    print("\nProceso finalizado.")


if __name__ == "__main__":
    main()
