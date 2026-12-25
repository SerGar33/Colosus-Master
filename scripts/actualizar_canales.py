import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.sync_api import sync_playwright


# =====================================================
# CONFIGURACION
# =====================================================

PAGINA = "https://tctelevision.com/envivo/"
CANAL_ID = "Tc Television HD.ec"
VIDEO_ID = "x84cxl0"

ARCHIVO = Path("IPTV MASTER1.m3u8")

TIEMPO_CARGA = 20000
TIMEOUT = 15000


# =====================================================
# VALIDACIONES BASICAS
# =====================================================

def url_valida(url):
    datos = urlparse(url)

    return (
        datos.scheme == "https"
        and bool(datos.netloc)
        and ".m3u8" in datos.path.lower()
    )


def es_video_correcto(url):
    return (
        VIDEO_ID in url
        and url_valida(url)
        and (
            urlparse(url).hostname or ""
        ).endswith("dailymotion.com")
    )


def obtener_referer():
    return {
        "Referer": PAGINA,
        "Origin": "https://tctelevision.com"
    }


# =====================================================
# DETECTAR ENLACES
# =====================================================

def buscar_stream(contexto):

    encontrados = set()

    pagina = contexto.new_page()

    def detectar(response):

        url = response.url

        if not es_video_correcto(url):
            return

        if not response.ok:
            return

        if url not in encontrados:
            encontrados.add(url)

            print(
                "[DETECTADO]",
                url.split("?")[0]
            )

    contexto.on("response", detectar)

    try:

        print("\nAbriendo TC Television...")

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

        pagina.wait_for_timeout(TIEMPO_CARGA)

    except Exception as error:

        print("Error al abrir la pagina:", error)

    finally:

        pagina.close()

    return sorted(encontrados)


# =====================================================
# VALIDAR MANIFIESTO HLS
# =====================================================

def descargar_manifiesto(contexto, url):

    try:

        respuesta = contexto.request.get(
            url,
            headers=obtener_referer(),
            timeout=TIMEOUT
        )

        if not respuesta.ok:

            print(
                "HTTP:",
                respuesta.status
            )

            return None

        texto = respuesta.text()

        if len(texto) > 2_000_000:
            print("Manifiesto demasiado grande.")
            return None

        return texto

    except Exception as error:

        print(
            "Error de validacion:",
            str(error)[:200]
        )

        return None


def analizar_hls(texto):

    if not texto:
        return None

    lineas = [
        linea.strip()
        for linea in texto.splitlines()
        if linea.strip()
    ]

    if not lineas:
        return None

    if lineas[0] != "#EXTM3U":
        return None

    # Detectar lista maestra
    if any(
        linea.startswith("#EXT-X-STREAM-INF:")
        for linea in lineas
    ):

        variantes = []

        for i, linea in enumerate(lineas):

            if not linea.startswith(
                "#EXT-X-STREAM-INF:"
            ):
                continue

            # Excluir variantes declaradas solo como audio
            codecs = re.search(
                r'CODECS="([^"]+)"',
                linea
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

            for siguiente in lineas[i + 1:]:

                if siguiente.startswith(
                    "#EXT-X-STREAM-INF:"
                ):
                    break

                if not siguiente.startswith("#"):

                    variantes.append(siguiente)
                    break

        if variantes:

            return {
                "tipo": "master",
                "variantes": variantes
            }

        return None

    # Detectar lista de segmentos
    if (
        any(
            linea.startswith("#EXT-X-TARGETDURATION:")
            for linea in lineas
        )
        and any(
            linea.startswith("#EXTINF:")
            for linea in lineas
        )
        and any(
            not linea.startswith("#")
            for linea in lineas
        )
    ):

        return {
            "tipo": "media",
            "variantes": []
        }

    return None


def validar_manifiesto(contexto, url):

    print(
        "\nValidando:",
        url.split("?")[0]
    )

    texto = descargar_manifiesto(
        contexto,
        url
    )

    resultado = analizar_hls(texto)

    if not resultado:

        print("Manifiesto HLS invalido.")
      
