"""Crea una segunda prueba sin borrar los vectores de la primera."""

from pathlib import Path
import shutil
import subprocess
import sys

import cv2
import numpy as np

import vectorizar_letras as lote
import vista_palabras as palabras


PROYECTO = Path(__file__).resolve().parent.parent
CORREGIDAS = PROYECTO / 'salida' / 'vistas_previas' / 'prueba_letras_corregidas'


def componente_principal(imagen):
    _, etiquetas, estadisticas, _ = cv2.connectedComponentsWithStats(
        (imagen < 128).astype(np.uint8), connectivity=8
    )
    if len(estadisticas) < 2:
        raise ValueError('No se encontró la tinta principal.')
    indice = 1 + int(np.argmax(estadisticas[1:, cv2.CC_STAT_AREA]))
    return etiquetas, estadisticas, indice


def cambiar_i():
    """Forma una i con el cuerpo de la l y el punto de la i escaneados."""
    carpeta = CORREGIDAS / 'entradas_potrace'
    ruta_i = carpeta / 'U+0069.png'
    ruta_l = carpeta / 'U+006C.png'
    imagen_i = cv2.imdecode(np.frombuffer(ruta_i.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
    imagen_l = cv2.imdecode(np.frombuffer(ruta_l.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
    if imagen_i is None or imagen_l is None:
        raise ValueError('No se pudo leer la i o la l para crear la nueva muestra.')

    etiquetas_i, datos_i, cuerpo_i = componente_principal(imagen_i)
    etiquetas_l, datos_l, cuerpo_l = componente_principal(imagen_l)
    x_i, y_i, w_i, h_i, _ = map(int, datos_i[cuerpo_i])
    x_l, y_l, w_l, h_l, _ = map(int, datos_l[cuerpo_l])

    # El punto se encuentra encima y cerca del cuerpo de la i.
    candidatos = []
    for indice in range(1, len(datos_i)):
        if indice == cuerpo_i:
            continue
        x, y, w, h, area = map(int, datos_i[indice])
        if area >= 3 and y + h < y_i and x + w >= x_i - 20 and x <= x_i + w_i + 20:
            candidatos.append(indice)
    if not candidatos:
        raise ValueError('No se pudo identificar el punto de la i.')
    punto = max(candidatos, key=lambda indice: int(datos_i[indice, cv2.CC_STAT_AREA]))
    xp, yp, wp, hp, _ = map(int, datos_i[punto])

    cuerpo_l_mascara = (etiquetas_l[y_l:y_l+h_l, x_l:x_l+w_l] == cuerpo_l).astype(np.uint8)
    # Reducimos la altura de la l a la del cuerpo original de la i; no ensanchamos el trazo.
    cuerpo_nuevo = cv2.resize(cuerpo_l_mascara, (w_l, h_i), interpolation=cv2.INTER_NEAREST)
    x_nuevo = int(round(xp + wp / 2 - w_l / 2))
    if x_nuevo < 0 or x_nuevo + w_l > imagen_i.shape[1]:
        raise ValueError('La posición del nuevo cuerpo de la i está fuera de la casilla.')
    nueva = np.full_like(imagen_i, 255)
    nueva[etiquetas_i == punto] = 0
    zona = nueva[y_i:y_i+h_i, x_nuevo:x_nuevo+w_l]
    zona[cuerpo_nuevo > 0] = 0
    exito, png = cv2.imencode('.png', nueva)
    if not exito:
        raise ValueError('No se pudo guardar la nueva i.')
    ruta_i.write_bytes(png.tobytes())
    return ruta_i


def main():
    node = shutil.which('node')
    if node is None:
        raise RuntimeError('No se encontró Node.js.')

    # El lote corregido se guarda aparte de la primera versión.
    lote.PRUEBA = CORREGIDAS
    lote.ENTRADAS = CORREGIDAS / 'entradas_potrace'
    lote.VECTORES = CORREGIDAS / 'vectores'
    lote.MANIFIESTO = CORREGIDAS / 'manifiesto.json'
    lote.LAMINA = CORREGIDAS / 'lamina_comparacion.svg'
    lote.LAMINA_LETRAS = CORREGIDAS / 'lamina_letras.svg'
    preparar_original = lote.preparar

    def sin_etiqueta(imagen):
        limpia = preparar_original(imagen)
        # Los fragmentos de etiquetas azules llegaban hasta esta zona.
        limpia[:85, :85] = 255
        return limpia

    lote.preparar = sin_etiqueta
    lote.main()
    ruta_i = cambiar_i()
    salida_i = CORREGIDAS / 'vectores' / 'U+0069.svg'
    subprocess.run([node, str(PROYECTO / 'src' / 'trazar_potrace.cjs'),
                    str(ruta_i), str(salida_i)], cwd=PROYECTO, check=True)

    import json
    trabajos = json.loads(lote.MANIFIESTO.read_text(encoding='utf-8'))
    lote.generar_lamina(trabajos)
    lote.generar_lamina_letras(trabajos)

    palabras.PRUEBA = CORREGIDAS
    palabras.VECTORES = CORREGIDAS / 'vectores'
    palabras.ENTRADAS = CORREGIDAS / 'entradas_potrace'
    palabras.SALIDA = CORREGIDAS / 'vista_palabras.svg'
    palabras.main()
    (CORREGIDAS / 'LEEME.txt').write_text(
        'SEGUNDA PRUEBA DE LAS LETRAS\n\n'
        'Se ocultan restos de las etiquetas impresas en la esquina de las casillas.\n'
        'La nueva i se crea con el punto original de la i y el cuerpo de la l,\n'
        'reducido en altura. La i original permanece en prueba_letras.\n\n'
        'lamina_comparacion.svg muestra cada recorte original junto al vector.\n'
        'lamina_letras.svg muestra las letras ampliadas individualmente.\n'
        'vista_palabras.svg presenta una alineación y tamaños provisionales.\n\n'
        'Para regenerar esta prueba desde la raíz del proyecto:\n'
        './.venv/Scripts/python.exe src/corregir_lote.py\n\n'
        'Este comando reemplaza los resultados dentro de prueba_letras_corregidas,\n'
        'pero no modifica los vectores originales de prueba_letras. Los PNG llamados\n'
        'vista_inicial son capturas y no se actualizan automáticamente.\n',
        encoding='utf-8',
    )
    print(f'Prueba corregida: {CORREGIDAS}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f'No se pudo crear la prueba corregida: {error}', file=sys.stderr)
        sys.exit(1)
