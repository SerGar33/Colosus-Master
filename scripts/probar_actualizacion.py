import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


# ==================================================
# CONFIGURACION
# ==================================================

ARCHIVO = Path("IPTV MASTER1.m3u8")

CANAL_ID = "Tc Television HD.ec"

PAGINA = "https://tctelevision.com/envivo/"

VIDEO_ID = "x7wijay"

TIEMPO_ESPERA = 30000


# ==================================================
# VALIDAR URL DEL CANAL
# ==================================================

def es_url_correcta(url):

    datos = urlparse(url)

    return (
        datos.scheme == "https"
        and datos.hostname == "cdndirector.dailymotion.com"
        and datos.path ==
        f"/cdn/live/video/{VIDEO_ID}.m3u8"
        and bool(datos.query)
    )


# ==================================================
# VALIDAR MANIFIESTO HLS
# ==================================================

def validar_hls(contenido):

    if not contenido:
        return False

    lineas = [
        linea.strip()
        for linea in contenido.splitlines()
        if linea.strip()
    ]

    if not lineas:
        return False

    if lineas[0] != "#EXTM3U":
        return False

    # Comprobar que contiene variantes multimedia
    for indice, linea in enumerate(lineas):

        if not linea.startswith("#EXT-X-STREAM-INF:"):
            continue

        codecs = re.search(
            r'CODECS="([^"]+)"',
            linea,
            re.IGNORECASE
        )

        if codecs:

            valor = codecs.group(1).lower()

            codecs_video = (
                "avc1",
                "hvc1",
                "hev1",
                "av01",
                "vp09"
            )

            if not any(
                codec in valor
                for codec in codecs_video
            ):
                continue

        # Comprobar URI de la variante
        for siguiente in lineas[indice + 1:]:

            if siguiente.startswith("#EXT-X-STREAM-INF:"):
                break

            if siguiente.startswith("#"):
                continue

            if siguiente:
                return True

    return False


# ==================================================
# EXTRAER M3U8 AUTOMATICAMENTE
# ==================================================

def extraer_m3u8():

    encontrados = {}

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
            }
        )

        pagina = contexto.new_page()

        def detectar(request):

            url = request.url

            if not es_url_correcta(url):
                return

            try:

                respuesta = request.response()

                if not respuesta:
                    return

                if not respuesta.ok:

                    print(
                        "Respuesta HTTP:",
                        respuesta.status
                    )

                    return

                contenido = respuesta.text()

                if validar_hls(contenido):

                    encontrados[url] = True

                    print(
                        "[M3U8 VALIDADO]",
                        url.split("?")[0]
                    )

                else:

                    print(
                        "[MANIFIESTO NO VALIDADO]",
                        url.split("?")[0]
                    )

            except Exception as error:

                print(
                    "Error al analizar respuesta:",
                    str(error)[:150]
                )

        contexto.on("requestfinished", detectar)

        try:

            pagina.goto(
                PAGINA,
                wait_until="domcontentloaded",
                timeout=60000
            )

            pagina.wait_for_timeout(5000)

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

        except Exception as error:

            print(
                "Error al cargar la pagina:",
                str(error)[:200]
            )

        finally:

            pagina.close()
            contexto.close()
            navegador.close()

    enlaces = list(encontrados)

    print(
        "\nManifiestos validos:",
        len(enlaces)
    )

    if len(enlaces) == 1:
        return enlaces[0]

    if len(enlaces) > 1:

        print(
            "Se encontraron varios enlaces validos."
        )

        print(
            "Se conserva la URL anterior para "
            "evitar seleccionar una incorrecta."
        )

    return None


# ==================================================
# ACTUALIZAR ARCHIVO IPTV
# ==================================================

def actualizar_lista(nueva_url):

    print("\nBuscando archivo IPTV...")

    print("Directorio:", Path.cwd())

    print("Archivo:", ARCHIVO.resolve())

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

    # Buscar canal por tvg-id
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
        "Canales encontrados:",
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


# ==================================================
# PROGRAMA PRINCIPAL
# ==================================================

def main():

    print("=" * 55)
    print("ACTUALIZADOR AUTOMATICO TC TELEVISION")
    print("=" * 55)

    nueva_url = extraer_m3u8()

    if not nueva_url:

        print(
            "\nNo se encontro un manifiesto "
            "HLS valido y unico."
        )

        print(
            "Se conserva la URL anterior."
        )

        return

    print(
        "\nEnlace seleccionado:",
        nueva_url.split("?")[0]
    )

    actualizar_lista(nueva_url)

    print("\nProceso finalizado.")


if __name__ == "__main__":
    main()
