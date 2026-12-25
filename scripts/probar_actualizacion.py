import re
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright


# ==========================================
# CONFIGURACION
# ==========================================

PAGINA = "https://tctelevision.com/envivo/"

ARCHIVO = Path("IPTV MASTER1.m3u8")

CANAL_ID = "Tc Television HD.ec"

VIDEO_ID = "x7wijay"

TIEMPO_ESPERA = 30000


# ==========================================
# IDENTIFICAR EL M3U8 CORRECTO
# ==========================================

def es_m3u8_correcto(url):

    datos = urlparse(url)

    return (
        datos.scheme == "https"
        and datos.hostname == "cdndirector.dailymotion.com"
        and datos.path ==
        f"/cdn/live/video/{VIDEO_ID}.m3u8"
        and bool(parse_qs(datos.query).get("sec"))
    )


# ==========================================
# EXTRAER IDENTIFICADORES DE VIDEO
# ==========================================

def obtener_video_id(url):

    coincidencia = re.search(
        r"/(?:video|embed/video)/([a-zA-Z0-9]+)",
        url
    )

    if coincidencia:
        return coincidencia.group(1)

    return None


# ==========================================
# INSPECCIONAR REPRODUCTORES
# ==========================================

def inspeccionar_reproductores(pagina):

    print("\nInspeccionando reproductores...")

    identificadores = set()

    for frame in pagina.frames:

        try:

            url_frame = frame.url

            print(
                "[FRAME]",
                url_frame.split("?")[0]
            )

            video_id = obtener_video_id(url_frame)

            if video_id:
                identificadores.add(video_id)

            # Buscar iframes y elementos de video
            elementos = frame.evaluate("""
                () => {
                    const resultado = [];

                    document.querySelectorAll(
                        "iframe, video, source"
                    ).forEach(elemento => {

                        const url =
                            elemento.src ||
                            elemento.getAttribute("src");

                        if (url) {
                            resultado.push(url);
                        }
                    });

                    return resultado;
                }
            """)

            for url in elementos:

                print(
                    "[REPRODUCTOR]",
                    url.split("?")[0]
                )

                video_id = obtener_video_id(url)

                if video_id:
                    identificadores.add(video_id)

        except Exception:
            continue

    print(
        "\nIdentificadores encontrados:",
        sorted(identificadores)
    )

    return identificadores


# ==========================================
# EXTRAER M3U8
# ==========================================

def extraer_m3u8():

    enlaces = []
    observados = set()

    print("\nBuscando transmisión de TC Television...")

    with sync_playwright() as p:

        navegador = p.chromium.launch(
            headless=True,
            args=[
                "--autoplay-policy=no-user-gesture-required"
            ]
        )

        contexto = navegador.new_context(
            viewport={
                "width": 1366,
                "height": 768
            },
            locale="es-EC",
            timezone_id="America/Guayaquil"
        )

        pagina = contexto.new_page()

        def detectar(response):

            url = response.url

            if ".m3u8" not in url.lower():
                return

            ruta = urlparse(url).path

            if ruta not in observados:

                observados.add(ruta)

                print(
                    "[M3U8 OBSERVADO]",
                    ruta
                )

            if not es_m3u8_correcto(url):
                return

            if not response.ok:

                print(
                    "[HTTP ERROR]",
                    response.status
                )

                return

            if url not in enlaces:

                enlaces.append(url)

                print(
                    "[M3U8 CORRECTO]",
                    url.split("?")[0]
                )

        contexto.on("response", detectar)

        try:

            pagina.goto(
                PAGINA,
                wait_until="domcontentloaded",
                timeout=60000
            )

            pagina.wait_for_timeout(5000)

            inspeccionar_reproductores(pagina)

            # Intentar iniciar reproductores HTML5
            for frame in pagina.frames:

                try:

                    frame.evaluate("""
                        () => {
                            document.querySelectorAll("video")
                            .forEach(video => {
                                video.muted = true;

                                video.play().catch(() => {});
                            });
                        }
                    """)

                except Exception:
                    pass

            pagina.wait_for_timeout(
                TIEMPO_ESPERA
            )

            # Segunda inspeccion tras cargar el video
            inspeccionar_reproductores(pagina)

        except Exception as error:

            print(
                "Error al cargar la pagina:",
                str(error)[:200]
            )

        finally:

            pagina.close()
            contexto.close()
            navegador.close()

    print(
        "\nTotal de enlaces correctos:",
        len(enlaces)
    )

    if enlaces:

        return enlaces[-1]

    print(
        "\nNo se detecto el manifiesto de",
        VIDEO_ID
    )

    return None


# ==========================================
# ACTUALIZAR LISTA IPTV
# ==========================================

def actualizar_lista(nueva_url):

    print("\nActualizando lista IPTV...")

    if not ARCHIVO.is_file():

        raise FileNotFoundError(
            f"No existe: {ARCHIVO}"
        )

    contenido = ARCHIVO.read_text(
        encoding="utf-8"
    )

    lineas = contenido.splitlines(
        keepends=True
    )

    coincidencias = []

    for i, linea in enumerate(lineas):

        if not linea.lstrip().startswith("#EXTINF:"):
            continue

        patron = (
            r'tvg-id\s*=\s*["\']'
            + re.escape(CANAL_ID)
            + r'["\']'
        )

        if re.search(patron, linea):
            coincidencias.append(i)

    print(
        "Entradas del canal:",
        len(coincidencias)
    )

    if len(coincidencias) != 1:

        raise ValueError(
            "El canal no aparece exactamente una vez."
        )

    inicio = coincidencias[0]

    for i in range(
        inicio + 1,
        len(lineas)
    ):

        texto = lineas[i].strip()

        if texto.startswith("#EXTINF:"):
            break

        if not texto or texto.startswith("#"):
            continue

        if texto == nueva_url:

            print(
                "La URL ya esta actualizada."
            )

            return False

        salto = (
            "\r\n"
            if lineas[i].endswith("\r\n")
            else "\n"
        )

        lineas[i] = nueva_url + salto

        ARCHIVO.write_text(
            "".join(lineas),
            encoding="utf-8",
            newline=""
        )

        print("\nACTUALIZACION REALIZADA")

        print("Canal:", CANAL_ID)

        print("Linea modificada:", i + 1)

        print(
            "Manifiesto:",
            nueva_url.split("?")[0]
        )

        return True

    raise ValueError(
        "No se encontro una URL debajo del canal."
    )


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print("=" * 55)
    print("ACTUALIZADOR AUTOMATICO TC TELEVISION")
    print("=" * 55)

    nueva_url = extraer_m3u8()

    if nueva_url is None:

        print(
            "\nNo se encontro la URL requerida."
        )

        print(
            "Se conserva la URL anterior."
        )

        return

    print(
        "\nURL seleccionada:",
        nueva_url.split("?")[0]
    )

    actualizar_lista(nueva_url)

    print("\nProceso finalizado.")


if __name__ == "__main__":
    main()
