from pathlib import Path

import cv2
import numpy as np


proyecto = Path(__file__).resolve().parent.parent

ruta_entrada = (
    proyecto / "salida" / "recortes" / "letras" / "U+0041.png"
)

# Leemos el recorte en escala de grises.
datos = np.frombuffer(ruta_entrada.read_bytes(), dtype=np.uint8)
imagen = cv2.imdecode(datos, cv2.IMREAD_GRAYSCALE)

if imagen is None:
    raise ValueError("No se pudo abrir el recorte de la A.")

# Excluimos los bordes y la etiqueta azul de la casilla.
zona_letra = imagen[40:-10, 60:-10]

# Convertimos los tonos oscuros en negro y los claros en blanco.
_, imagen_limpia = cv2.threshold(
    zona_letra, 190, 255, cv2.THRESH_BINARY
)

# Trabajamos con la tinta en blanco para cerrar huecos pequeños.
tinta = cv2.bitwise_not(imagen_limpia)
area = np.ones((3, 3), dtype=np.uint8)
tinta_reparada = cv2.morphologyEx(tinta, cv2.MORPH_CLOSE, area)
imagen_reparada = cv2.bitwise_not(tinta_reparada)

carpeta_salida = proyecto / "salida" / "vistas_previas"
carpeta_salida.mkdir(parents=True, exist_ok=True)

ruta_salida = carpeta_salida / "A_reparada.png"
exito, png = cv2.imencode(".png", imagen_reparada)

if exito:
    ruta_salida.write_bytes(png.tobytes())
    print(f"Imagen guardada en: {ruta_salida}")
else:
    print("No se pudo guardar la imagen.")
    
