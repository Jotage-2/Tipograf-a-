"""Prepara la A escaneada y pide a Potrace que la convierta a SVG."""

from pathlib import Path
import shutil
import subprocess
import sys

import cv2
import numpy as np


PROYECTO = Path(__file__).resolve().parent.parent
RECORTE = PROYECTO / "salida" / "recortes" / "letras" / "U+0041.png"
VISTAS = PROYECTO / "salida" / "vistas_previas"
ENTRADA_POTRACE = VISTAS / "A_potrace_entrada.png"
SALIDA_VECTOR = VISTAS / "A_potrace_suave.svg"
TRAZADOR = PROYECTO / "src" / "trazar_potrace.cjs"


def main():
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("No se encontró Node.js. Instálalo o agrégalo al PATH.")
    if not RECORTE.is_file():
        raise FileNotFoundError(f"No se encontró el recorte de la A: {RECORTE}")

    datos = np.frombuffer(RECORTE.read_bytes(), dtype=np.uint8)
    imagen = cv2.imdecode(datos, cv2.IMREAD_GRAYSCALE)
    if imagen is None:
        raise ValueError(f"No se pudo abrir la imagen: {RECORTE}")

    # Estos márgenes son específicos de la casilla de la A de la plantilla.
    zona_letra = imagen[40:-10, 60:-10]
    _, limpia = cv2.threshold(zona_letra, 190, 255, cv2.THRESH_BINARY)
    filas, columnas = np.where(limpia < 128)
    if filas.size == 0:
        raise ValueError("No se detectó tinta en la casilla de la A.")

    # Acercamos la imagen a la tinta dejando 15 píxeles de margen.
    arriba = max(0, int(filas.min()) - 15)
    abajo = min(limpia.shape[0], int(filas.max()) + 16)
    izquierda = max(0, int(columnas.min()) - 15)
    derecha = min(limpia.shape[1], int(columnas.max()) + 16)
    entrada = limpia[arriba:abajo, izquierda:derecha]

    exito, png = cv2.imencode(".png", entrada)
    if not exito:
        raise RuntimeError("No se pudo codificar la imagen de entrada.")
    VISTAS.mkdir(parents=True, exist_ok=True)
    ENTRADA_POTRACE.write_bytes(png.tobytes())

    subprocess.run(
        [node, str(TRAZADOR), str(ENTRADA_POTRACE), str(SALIDA_VECTOR)],
        cwd=PROYECTO,
        check=True,
    )
    print(f"Muestra preparada: {ENTRADA_POTRACE}")
    print(f"Vector generado: {SALIDA_VECTOR}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"No se pudo vectorizar la muestra: {error}", file=sys.stderr)
        sys.exit(1)
