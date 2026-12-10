from pathlib import Path

import cv2
import numpy as np


# Ubicamos la carpeta principal del proyecto.
proyecto = Path(__file__).resolve().parent.parent
carpeta_entrada = proyecto / "entrada"

# Buscamos los archivos PNG dentro de entrada.
imagenes = sorted(carpeta_entrada.glob("*.png"))

if not imagenes:
    print("No se encontraron imágenes PNG en la carpeta entrada.")

for ruta_imagen in imagenes:
    # Leemos el archivo y lo convertimos en una imagen de OpenCV.
    contenido = ruta_imagen.read_bytes()
    datos = np.frombuffer(contenido, dtype=np.uint8)
    imagen = cv2.imdecode(datos, cv2.IMREAD_COLOR)

    if imagen is None:
        print(f"No se pudo abrir: {ruta_imagen.name}")
        continue

    alto, ancho = imagen.shape[:2]
    print(f"{ruta_imagen.name}: {ancho} x {alto} píxeles")
    
        # La hoja de letras está en el archivo pagina 2.png.
    if ruta_imagen.name == "pagina 2.png":
        caracteres = list(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            "abcdefghijklmnopqrstuvwxyz"
            "Ññ"
        )

        columnas = 6
        filas = 9

        # Límites aproximados de la cuadrícula en tu escaneo.
        izquierda = 280
        derecha = 2430
        arriba = 745
        abajo = 3240

        ancho_casilla = (derecha - izquierda) / columnas
        alto_casilla = (abajo - arriba) / filas

        carpeta_salida = proyecto / "salida" / "recortes" / "letras"
        carpeta_salida.mkdir(parents=True, exist_ok=True)

        for indice, caracter in enumerate(caracteres):
            fila = indice // columnas
            columna = indice % columnas

            x1 = round(izquierda + columna * ancho_casilla)
            x2 = round(izquierda + (columna + 1) * ancho_casilla)
            y1 = round(arriba + fila * alto_casilla)
            y2 = round(arriba + (fila + 1) * alto_casilla)

            casilla = imagen[y1:y2, x1:x2]

            nombre = f"U+{ord(caracter):04X}.png"
            ruta_salida = carpeta_salida / nombre

            exito, png = cv2.imencode(".png", casilla)

            if exito:
                ruta_salida.write_bytes(png.tobytes())
                print(f"Guardada {caracter}: {nombre}")
            else:
                print(f"No se pudo guardar la casilla de {caracter}.")
