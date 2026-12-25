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
# IDENTIFICAR URL M3U8 CORRECTA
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
# EXTRAER URL AUTOMATICAMENTE
# ==========================================

def extraer_m3u8():

    enlaces = []

    print("\nBuscando M3U8 de TC Television...")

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
            }
        )

        pagina = contexto.new_page()

        def detectar(response):

            url = response.url

            # Mostrar los enlaces M3U8 observados
            if ".m3u8" in url.lower():

                print(
                    "[M3U8 OBSERVADO]",
                    url.split("?")[0]
                )

            # Filtrar exclusivamente x7wijay
            if not es_m3u8_correcto(url):
                return

            # Comprobar respuesta HTTP
            if not response.ok:

                print(
                    "Respuesta HTTP:",
                    response.status
                )

                return

            # Evitar duplicados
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

            # Intentar reproducir videos HTML5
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

        # Seleccionar el ultimo enlace detectado
        return enlaces[-1]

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

    # Buscar el canal por tvg-id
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

    # Buscar la URL correspondiente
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

    print("=" * 50)
    print("ACTUALIZADOR AUTOMATICO IPTV")
    print("=" * 50)

    nueva_url = extraer_m3u8()

    if nueva_url is None:

        print(
            "\nNo se encontro un M3U8 nuevo."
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
