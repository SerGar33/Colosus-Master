import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


# ==================================================
# CONFIGURACION
# ==================================================

PAGINA = "https://tctelevision.com/envivo/"

VIDEO_ID = "x7wijay"

CANAL_ID = "Tc Television HD.ec"

ARCHIVO_IPTV = Path("IPTV MASTER1.m3u8")

ARCHIVO_MASTER = Path("TC_Television_Master.m3u8")

URL_MASTER = (
    "https://raw.githubusercontent.com/"
    "SerGar33/Colosus-Master/main/"
    "TC_Television_Master.m3u8"
)

TIEMPO_ESPERA = 30000


# ==================================================
# IDENTIFICAR PISTAS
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

    if datos.path.endswith("/live-h264-720.m3u8"):
        return "video"

    if datos.path.endswith("/live-aac-128.m3u8"):
        return "audio"

    return None


# ==================================================
# EXTRAER AUDIO Y VIDEO
# ==================================================

def extraer_pistas():

    pistas = {
        "video": None,
        "audio": None
    }

    observados = set()

    print("\nBuscando pistas de TC Television...")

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

        # ------------------------------------------
        # CAPTURAR RESPUESTAS
        # ------------------------------------------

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

            tipo = identificar_pista(url)

            if tipo is None:
                return

            if not response.ok:

                print(
                    "[HTTP ERROR]",
                    response.status,
                    tipo
                )

                return

            pistas[tipo] = url

            print(
                "[PISTA DETECTADA]",
                tipo.upper()
            )

        contexto.on("response", detectar)

        # ------------------------------------------
        # ABRIR PAGINA
        # ------------------------------------------

        try:

            pagina.goto(
                PAGINA,
                wait_until="domcontentloaded",
                timeout=60000
            )

            pagina.wait_for_timeout(5000)

            # Intentar iniciar videos HTML5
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

    return pistas


# ==================================================
# CREAR MANIFIESTO MAESTRO
# ==================================================

def crear_master_hls(url_video, url_audio):

    print("\nCreando manifiesto maestro...")

    # BANDWIDTH es un valor de referencia.
    # No representa una medicion real del stream.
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

    anterior = None

    if ARCHIVO_MASTER.exists():

        anterior = ARCHIVO_MASTER.read_text(
            encoding="utf-8"
        )

    if anterior == contenido:

        print(
            "El manifiesto maestro ya esta actualizado."
        )

        return False

    ARCHIVO_MASTER.write_text(
        contenido,
        encoding="utf-8"
    )

    print(
        "TC_Television_Master.m3u8 generado."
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

        print("\nLISTA IPTV ACTUALIZADA")

        print("Canal:", CANAL_ID)

        print("Linea modificada:", i + 1)

        return True

    raise ValueError(
        "No se encontro una URL debajo del canal."
    )


# ==================================================
# PROGRAMA PRINCIPAL
# ==================================================

def main():

    print("=" * 55)
    print("ACTUALIZADOR TC TELEVISION - AUDIO Y VIDEO")
    print("=" * 55)

    # Verificar la lista antes de crear archivos
    if not ARCHIVO_IPTV.is_file():

        raise FileNotFoundError(
            f"No existe: {ARCHIVO_IPTV}"
        )

    pistas = extraer_pistas()

    url_video = pistas["video"]
    url_audio = pistas["audio"]

    print("\nRESULTADOS")

    print(
        "Video encontrado:",
        bool(url_video)
    )

    print(
        "Audio encontrado:",
        bool(url_audio)
    )

    if not url_video or not url_audio:

        print(
            "\nNo se encontraron ambas pistas "
            "del video requerido."
        )

        print(
            "No se modificaran los archivos."
        )

        return

    # Evitar mezclar pistas de sesiones distintas
    base_video = url_video.rsplit("/s/", 1)[0]
    base_audio = url_audio.rsplit("/s/", 1)[0]

    if base_video != base_audio:

        print(
            "Las pistas proceden de rutas diferentes."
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

    print("\nProceso finalizado correctamente.")


if __name__ == "__main__":
    main()
