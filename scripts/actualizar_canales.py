import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


# ==========================================
# CONFIGURACION
# ==========================================

PAGINA = "https://tctelevision.com/envivo/"
ARCHIVO = Path("IPTV MASTER1.m3u8")

CANAL_ID = "Tc Television HD.ec"
VIDEO_ID = "x7wijay"

ESPERA_MS = 25000


# ==========================================
# IDENTIFICAR MANIFIESTOS
# ==========================================

def es_candidato(url):

    datos = urlparse(url)

    return (
        datos.scheme == "https"
        and datos.hostname == "cdndirector.dailymotion.com"
        and datos.path ==
        f"/cdn/live/video/{VIDEO_ID}.m3u8"
    )


def analizar_hls(texto):

    lineas = [
        linea.strip()
        for linea in texto.splitlines()
        if linea.strip()
    ]

    if not lineas or lineas[0] != "#EXTM3U":
        return False

    # Buscar variantes de video
    for indice, linea in enumerate(lineas):

        if not linea.startswith("#EXT-X-STREAM-INF:"):
            continue

        atributos = linea.upper()

        # Rechazar variantes declaradas solo como audio
        codecs = re.search(
            r'CODECS="([^"]+)"',
            linea,
            re.IGNORECASE
        )

        if codecs:
            valor = codecs.group(1).lower()

            if not any(
                codec in valor
                for codec in (
                    "avc1", "hvc1", "hev1",
                    "av01", "vp09"
                )
            ):
                continue

        # Comprobar que tenga URI
        for siguiente in lineas[indice + 1:]:

            if siguiente.startswith("#EXT-X-STREAM-INF:"):
                break

            if siguiente.startswith("#"):
                continue

            if siguiente:
                return True

    return False


# ==========================================
# EXTRAER DESDE EL NAVEGADOR
# ==========================================

def buscar_stream(contexto):

    encontrados = {}

    pagina = contexto.new_page()

    def procesar_solicitud(request):

        url = request.url

        if not es_candidato(url):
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

            valido = analizar_hls(contenido)

            encontrados[url] = valido

            if valido:
                print(
                    "[HLS VALIDO]",
                    url.split("?")[0]
                )
            else:
                print(
                    "[HLS NO VALIDADO]",
                    url.split("?")[0]
                )

        except Exception as error:

            print(
                "Error de lectura:",
                str(error)[:150]
            )

    contexto.on(
        "requestfinished",
        procesar_solicitud
    )

    try:

        print("\nAbriendo TC Television...")

        pagina.goto(
            PAGINA,
            wait_until="domcontentloaded",
            timeout=60000
        )

        pagina.wait_for_timeout(5000)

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

        pagina.wait_for_timeout(ESPERA_MS)

    except Exception as error:

        print(
            "Error de navegacion:",
            str(error)[:200]
        )

    finally:

        pagina.close()

    validos = [
        url
        for url, valido in encontrados.items()
        if valido
    ]

    print(
        "\nManifiestos validos encontrados:",
        len(validos)
    )

    return validos


# ==========================================
# ACTUALIZAR CANAL
# ==========================================

def actualizar_canal(nueva_url):

    if not ARCHIVO.exists():

        print("ERROR: No existe el archivo IPTV.")
        return False

    contenido = ARCHIVO.read_text(
        encoding="utf-8"
    )

    lineas = contenido.splitlines(
        keepends=True
    )

    posiciones = []

    for indice, linea in enumerate(lineas):

        if not linea.startswith("#EXTINF:"):
            continue

        coincidencia = re.search(
            r'tvg-id="([^"]+)"',
            linea
        )

        if (
            coincidencia
            and coincidencia.group(1) == CANAL_ID
        ):
            posiciones.append(indice)

    if len(posiciones) != 1:

        print(
            "ERROR: Entradas del canal:",
            len(posiciones)
        )

        return False

    indice = posiciones[0]

    for siguiente in range(
        indice + 1,
        len(lineas)
    ):

        actual = lineas[siguiente].strip()

        if actual.startswith("#EXTINF:"):
            break

        if not actual or actual.startswith("#"):
            continue

        if actual == nueva_url:

            print("La URL ya esta actualizada.")
            return False

        salto = (
            "\r\n"
            if lineas[siguiente].endswith("\r\n")
            else "\n"
        )

        lineas[siguiente] = nueva_url + salto

        ARCHIVO.write_text(
            "".join(lineas),
            encoding="utf-8",
            newline=""
        )

        print(
            "\nTC TV HD actualizado correctamente."
        )

        return True

    print("ERROR: No se encontro la URL del canal.")
    return False


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print("=" * 55)
    print("ACTUALIZADOR TC TELEVISION")
    print("=" * 55)

    with sync_playwright() as playwright:

        navegador = playwright.chromium.launch(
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

        try:

            enlaces = buscar_stream(contexto)

            if not enlaces:

                print(
                    "\nNo se encontro un manifiesto "
                    "HLS valido para x7wijay."
                )

                print(
                    "La lista IPTV no se modificara."
                )

                return

            # No elegir arbitrariamente entre
            # manifiestos diferentes
            if len(enlaces) != 1:

                print(
                    "\nSe encontraron varios manifiestos."
                )

                print(
                    "No se actualiza para evitar errores."
                )

                return

            actualizar_canal(enlaces[0])

        finally:

            contexto.close()
            navegador.close()

    print("\nProceso finalizado.")


if __name__ == "__main__":
    main()
