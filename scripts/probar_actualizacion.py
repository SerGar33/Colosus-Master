import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


# ==================================================
# CONFIGURACION
# ==================================================

PAGINA = "https://tctelevision.com/envivo/"

VIDEO_ID = "x84cxl0"

CANAL_ID = "Tc Television HD.ec"

ARCHIVO_IPTV = Path("IPTV MASTER1.m3u8")

ARCHIVO_MASTER = Path("TC_Television_Master.m3u8")

URL_MASTER = (
    "https://raw.githubusercontent.com/"
    "SerGar33/Colosus-Master/main/"
    "TC_Television_Master.m3u8"
)

TIEMPO_ESPERA = 30000
TIMEOUT = 15000


# ==================================================
# IDENTIFICAR PISTAS DETECTADAS
# ==================================================

def identificar_pista(url):

    datos = urlparse(url)

    if datos.scheme != "https":
        return None

    if not datos.hostname:
        return None

    if not datos.hostname.endswith(".dmcdn.net"):
        return None

    if f"/{VIDEO_ID}/s/" not in datos.path:
        return None

    if datos.path.endswith("/live-h264-380.m3u8"):
        return "video"

    if datos.path.endswith("/live-aac-64.m3u8"):
        return "audio"

    return None


# ==================================================
# EXTRAER PISTAS DE LA PAGINA
# ==================================================

def extraer_pistas(contexto):

    pistas = {
        "video": None,
        "audio": None
    }

    observados = set()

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
                ruta.split("/")[-1]
            )

        tipo = identificar_pista(url)

        if tipo is None:
            return

        if not response.ok:

            print(
                "[HTTP ERROR]",
                response.status
            )

            return

        pistas[tipo] = url

        print(
            "[PISTA ENCONTRADA]",
            tipo.upper()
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

    return pistas


# ==================================================
# CONSTRUIR VARIANTES DE MAYOR CALIDAD
# ==================================================

def construir_variantes(url_video, url_audio):

    video_720 = url_video.replace(
        "/live-h264-380.m3u8",
        "/live-h264-720.m3u8"
    )

    audio_128 = url_audio.replace(
        "/live-aac-64.m3u8",
        "/live-aac-128.m3u8"
    )

    return video_720, audio_128


# ==================================================
# COMPROBAR DISPONIBILIDAD
# ==================================================

def comprobar_url(contexto, url):

    try:

        respuesta = contexto.request.get(
            url,
            timeout=TIMEOUT,
            headers={
                "Referer": PAGINA
            }
        )

        if not respuesta.ok:

            print(
                "HTTP:",
                respuesta.status
            )

            return False

        # Comprobacion basica del contenido
        texto = respuesta.text()

        if texto.lstrip().startswith("#EXTM3U"):

            return True

        return False

    except Exception as error:

        print(
            "No se pudo comprobar:",
            str(error)[:150]
        )

        return False


# ==================================================
# SELECCIONAR PISTAS
# ==================================================

def seleccionar_pistas(contexto, pistas):

    url_video = pistas["video"]
    url_audio = pistas["audio"]

    if not url_video or not url_audio:

        print(
            "No se encontraron ambas pistas."
        )

        return None, None

    # Evitar mezclar transmisiones diferentes
    base_video = url_video.rsplit("/s/", 1)[0]
    base_audio = url_audio.rsplit("/s/", 1)[0]

    if base_video != base_audio:

        print(
            "Las pistas pertenecen a rutas diferentes."
        )

        return None, None

    video_720, audio_128 = construir_variantes(
        url_video,
        url_audio
    )

    print("\nComprobando video 720...")

    if comprobar_url(contexto, video_720):

        url_video = video_720

        print("Video 720 disponible.")

    else:

        print(
            "Video 720 no disponible o no verificable."
        )

        print(
            "Se conserva video 380."
        )

    print("\nComprobando audio 128...")

    if comprobar_url(contexto, audio_128):

        url_audio = audio_128

        print("Audio 128 disponible.")

    else:

        print(
            "Audio 128 no disponible o no verificable."
        )

        print(
            "Se conserva audio 64."
        )

    return url_video, url_audio


# ==================================================
# CREAR MANIFIESTO MAESTRO
# ==================================================

def crear_master_hls(url_video, url_audio):

    print("\nCreando manifiesto maestro...")

    # BANDWIDTH es un valor provisional.
    # Debe ajustarse a los datos reales del stream.
    contenido = (
        "#EXTM3U\n"
        "#EXT-X-VERSION:3\n"
        '#EXT-X-MEDIA:TYPE=AUDIO,'
        'GROUP-ID="audio",'
        'NAME="Espanol",'
        'DEFAULT=YES,'
        'AUTOSELECT=YES,'
        f'URI="{url_audio}"\n'
        '#EXT-X-STREAM-INF:BANDWIDTH=3000000,'
        'AUDIO="audio"\n'
        f"{url_video}\n"
    )

    if ARCHIVO_MASTER.exists():

        anterior = ARCHIVO_MASTER.read_text(
            encoding="utf-8"
        )

        if anterior == contenido:

            print(
                "El manifiesto ya esta actualizado."
            )

            return False

    ARCHIVO_MASTER.write_text(
        contenido,
        encoding="utf-8"
    )

    print(
        "TC_Television_Master.m3u8 actualizado."
    )

    return True


# ==================================================
# ACTUALIZAR LISTA IPTV
# ==================================================

def actualizar_lista(nueva_url):

    print("\nActualizando lista IPTV...")

    if not ARCHIVO_IPTV.is_file():

        raise FileNotFoundError(
            f"No existe: {ARCHIVO_IPTV}"
        )

    contenido = ARCHIVO_IPTV.read_text(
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
                "La URL IPTV ya esta actualizada."
            )

            return False

        salto = (
            "\r\n"
            if lineas[i].endswith("\r\n")
            else "\n"
        )

        lineas[i] = nueva_url + salto

        ARCHIVO_IPTV.write_text(
            "".join(lineas),
            encoding="utf-8",
            newline=""
        )

        print(
            "LISTA IPTV ACTUALIZADA"
        )

        return True

    raise ValueError(
        "No se encontro la URL del canal."
    )


# ==================================================
# PROGRAMA PRINCIPAL
# ==================================================

def main():

    print("=" * 55)
    print("ACTUALIZADOR TC TELEVISION")
    print("=" * 55)

    if not ARCHIVO_IPTV.is_file():

        raise FileNotFoundError(
            f"No existe: {ARCHIVO_IPTV}"
        )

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

        try:

            pistas = extraer_pistas(contexto)

            print("\nPISTAS DETECTADAS")

            print(
                "Video:",
                bool(pistas["video"])
            )

            print(
                "Audio:",
                bool(pistas["audio"])
            )

            url_video, url_audio = seleccionar_pistas(
                contexto,
                pistas
            )

            if not url_video or not url_audio:

                print(
                    "\nNo se encontraron pistas compatibles."
                )

                print(
                    "No se modificaran los archivos."
                )

                return

            crear_master_hls(
                url_video,
                url_audio
            )

            actualizar_lista(
                URL_MASTER
            )

        finally:

            contexto.close()
            navegador.close()

    print("\nProceso finalizado.")


if __name__ == "__main__":
    main()
