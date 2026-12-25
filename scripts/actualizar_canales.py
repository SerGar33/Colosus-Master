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
