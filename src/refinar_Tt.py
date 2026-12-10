"""Prueba de reparación localizada en la unión de T y en el trazo de t."""

from pathlib import Path
import shutil
import subprocess
import sys

import cv2
import numpy as np

from refinar_muestras import rellenar_huecos_pequenos

PROYECTO = Path(__file__).resolve().parent.parent
ENTRADAS = PROYECTO / 'salida' / 'vistas_previas' / 'prueba_letras_corregidas' / 'entradas_potrace'
SALIDA = PROYECTO / 'salida' / 'vistas_previas' / 'refinamiento_Tt'
TRAZADOR = PROYECTO / 'src' / 'trazar_potrace.cjs'

# Coordenadas específicas de las casillas escaneadas por el usuario.
# Formato: izquierda, arriba, derecha, abajo.
REGIONES = {
    'T': (115, 108, 145, 145),
    't': (77, 135, 104, 195),
}


def main():
    node = shutil.which('node')
    if not node:
        raise RuntimeError('No se encontró Node.js.')
    SALIDA.mkdir(parents=True, exist_ok=True)
    for letra, (x1, y1, x2, y2) in REGIONES.items():
        codigo = f'U+{ord(letra):04X}'
        origen = ENTRADAS / f'{codigo}.png'
        if not origen.is_file():
            raise FileNotFoundError(f'Falta la imagen {origen}')
        original = cv2.imdecode(np.frombuffer(origen.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
        if original is None:
            raise ValueError(f'No se pudo leer {origen}')

        cerrada, puntitos = rellenar_huecos_pequenos(original)
        tinta = cv2.bitwise_not(cerrada)
        region = tinta[y1:y2, x1:x2]
        region[:] = cv2.morphologyEx(region, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        reparada = cv2.bitwise_not(tinta)
        cambiados = int(np.count_nonzero(original != reparada))

        exito, png = cv2.imencode('.png', reparada)
        if not exito:
            raise RuntimeError(f'No se pudo preparar {letra}')
        entrada = SALIDA / f'{codigo}_local.png'
        svg = SALIDA / f'{codigo}_local.svg'
        entrada.write_bytes(png.tobytes())
        subprocess.run([node, str(TRAZADOR), str(entrada), str(svg)], cwd=PROYECTO, check=True)
        print(f'{letra}: {puntitos} píxeles interiores, {cambiados} píxeles cambiados en total.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print(f'No se pudo completar la prueba: {error}', file=sys.stderr)
        sys.exit(1)
