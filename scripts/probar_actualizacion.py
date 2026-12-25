import re
from pathlib import Path

ARCHIVO = Path("IPTV MASTER1.m3u8")
CANAL_ID = "Tc Television HD.ec"

# URL que proporcionaste para la prueba
NUEVA_URL = (
    "https://cdndirector.dailymotion.com/cdn/live/video/"
    "x7wijay.m3u8?sec="
    "i6rgHM-geNlIa1pL86B6-bDUXJ98hZyVWYgNKuwLwTUQ9uRhGB1g0Cu5sgHZy9ZFNAAAhCWwMptalzDr8NZZI1_c1C1K4SjAvZ9Rx-2hJwHpgQQ8y9rjWCB9BgsAIFzb"
)


def main():

    print("Directorio actual:", Path.cwd())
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

    print("Canales encontrados:", len(coincidencias))

    if len(coincidencias) != 1:
        raise ValueError(
            "El canal no aparece exactamente una vez."
        )

    inicio = coincidencias[0]

    for i in range(inicio + 1, len(lineas)):

        texto = lineas[i].strip()

        if texto.startswith("#EXTINF:"):
            break

        if not texto or texto.startswith("#"):
            continue

        if texto == NUEVA_URL:
            print("La URL ya coincide.")
            return

        salto = (
            "\r\n"
            if lineas[i].endswith("\r\n")
            else "\n"
        )

        lineas[i] = NUEVA_URL + salto

        ARCHIVO.write_text(
            "".join(lineas),
            encoding="utf-8",
            newline=""
        )

        print("ACTUALIZACION REALIZADA")
        print("Canal:", CANAL_ID)
        print("Linea modificada:", i + 1)
        return

    raise ValueError(
        "No se encontro una URL debajo del canal."
    )


if __name__ == "__main__":
    main()
