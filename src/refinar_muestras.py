"""Prueba un relleno localizado en b y g sin cambiar el lote anterior."""

from pathlib import Path
import shutil
import subprocess
import sys

import cv2
import numpy as np

PROYECTO = Path(__file__).resolve().parent.parent
PRUEBA = PROYECTO / 'salida' / 'vistas_previas' / 'prueba_letras_corregidas'
ENTRADAS = PRUEBA / 'entradas_potrace'
SALIDA = PROYECTO / 'salida' / 'vistas_previas' / 'refinamiento_local'
TRAZADOR = PROYECTO / 'src' / 'trazar_potrace.cjs'
MUESTRAS = ('b', 'g')
MAX_PIXELES = 3


def rellenar_huecos_pequenos(imagen):
    """Rellena regiones blancas cerradas de hasta tres píxeles."""
    alto, ancho = imagen.shape
    _, etiquetas, regiones, _ = cv2.connectedComponentsWithStats(
        (imagen > 127).astype(np.uint8), connectivity=8
    )
    reparada = imagen.copy()
    rellenados = 0
    for indice, (x, y, w, h, area) in enumerate(regiones[1:], start=1):
        dentro = x > 0 and y > 0 and x + w < ancho and y + h < alto
        if dentro and area <= MAX_PIXELES:
            reparada[etiquetas == indice] = 0
            rellenados += int(area)
    return reparada, rellenados


def main():
    node = shutil.which('node')
    if not node:
        raise RuntimeError('No se encontró Node.js.')
    SALIDA.mkdir(parents=True, exist_ok=True)
    for letra in MUESTRAS:
        codigo = f'U+{ord(letra):04X}'
        original = ENTRADAS / f'{codigo}.png'
        if not original.is_file():
            raise FileNotFoundError(f'Falta {original}; ejecuta src/corregir_lote.py')
        imagen = cv2.imdecode(np.frombuffer(original.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
        if imagen is None:
            raise ValueError(f'No se pudo leer {original}')
        reparada, cantidad = rellenar_huecos_pequenos(imagen)
        exito, png = cv2.imencode('.png', reparada)
        if not exito:
            raise RuntimeError(f'No se pudo codificar {letra}')
        entrada = SALIDA / f'{letra}_relleno.png'
        vector = SALIDA / f'{letra}_relleno.svg'
        entrada.write_bytes(png.tobytes())
        subprocess.run([node, str(TRAZADOR), str(entrada), str(vector)], cwd=PROYECTO, check=True)
        print(f'{letra}: {cantidad} píxeles rellenados; vector: {vector}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f'No se pudo completar la prueba: {error}', file=sys.stderr)
        sys.exit(1)
