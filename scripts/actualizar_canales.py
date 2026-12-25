import re
from pathlib import Path
from playwright.sync_api import sync_playwright

# CONFIGURACIÓN
PAGINA = "https://tctelevision.com/envivo/"
CANAL = "Tc Television HD.ec"
ARCHIVO = Path("IPTV MASTER1.m3u8")


def buscar_stream():

    enlaces = set()

    with sync_playwright() as p:

        navegador = p.chromium.launch(
            headless=True,
            args=["--autoplay-policy=no-user-gesture-required"]
        )

        contexto = navegador.new_context(
            viewport={"width": 1366, "height": 768}
        )

        pagina = contexto.new_page()

        def detectar(response):

            url = response.url

            if ".m3u8" in url.lower():
                enlaces.add(url)
                print("Detectado:", url)

        contexto.on("response", detectar)

        try:
            pagina.goto(
                PAGINA,
                wait_until="domcontentloaded",
                timeout=60000
            )

            # Intentar reproducir vídeos HTML5
            for frame in pagina.frames:

                try:
                    frame.evaluate("""
                        () => {
                            document.querySelectorAll('video')
                            .forEach(v => {
                                v.muted = true;
                                v.play().catch(() => {});
                            });
                        }
                    """)

                except Exception:
                    pass

            pagina.wait_for_timeout(20000)

        except Exception as error:
            print("Error:", error)

        navegador.close()

    return sorted(enlaces)


def actualizar_canal(nueva_url):

    contenido = ARCHIVO.read_text(
        encoding="utf-8"
    )

    lineas = contenido.splitlines(keepends=True)

    encontrado = False

    for i, linea in enumerate(lineas):

        if not linea.startswith("#EXTINF:"):
            continue

        # Identificar el canal por tvg-id
        coincidencia = re.search(
            r'tvg-id="([^"]+)"',
            linea
        )

        if not coincidencia:
            continue

        if coincidencia.group(1) != CANAL:
            continue

        print(f"Canal encontrado: {CANAL}")

        # Buscar la URL debajo de EXTINF
        for j in range(i + 1, len(lineas)):

            texto = lineas[j].strip()

            if texto.startswith("#EXTINF:"):
                break

            if texto and not texto.startswith("#"):

                if texto == nueva_url:
                    print("La URL ya está actualizada.")
                    return

                print(f"URL anterior: {texto}")
                print(f"URL nueva: {nueva_url}")

                salto = (
                    "\r\n"
                    if lineas[j].endswith("\r\n")
                    else "\n"
                )

                lineas[j] = nueva_url + salto

                encontrado = True
                break

        if encontrado:
            break

    if encontrado:

        ARCHIVO.write_text(
            "".join(lineas),
            encoding="utf-8"
        )

        print("TC TV HD actualizado correctamente.")

    else:

        print("No se encontró el canal o su URL.")


def main():

    print("Buscando transmisión de TC Televisión...")

    enlaces = buscar_stream()

    if len(enlaces) == 1:

        actualizar_canal(enlaces[0])

    elif len(enlaces) > 1:

        print("Se encontraron varios enlaces:")
        for enlace in enlaces:
            print(enlace)

        print("No se actualiza para evitar elegir uno incorrecto.")

    else:

        print("No se encontró ningún M3U8.")
        print("Se conserva el enlace anterior.")


if __name__ == "__main__":
    main()
