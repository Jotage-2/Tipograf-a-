"""Recorta y vectoriza las 42 casillas de acentos, números y signos."""

from pathlib import Path
import json
import shutil
import subprocess
import sys

import cv2
import numpy as np

import vectorizar_letras as laminas


PROYECTO = Path(__file__).resolve().parent.parent
ESCANEO = PROYECTO / 'entrada' / 'pagina 1 .png'
RECORTES = PROYECTO / 'salida' / 'recortes' / 'simbolos'
PRUEBA = PROYECTO / 'salida' / 'vistas_previas' / 'prueba_simbolos'
ENTRADAS = PRUEBA / 'entradas_potrace'
VECTORES = PRUEBA / 'vectores'
MANIFIESTO = PRUEBA / 'manifiesto.json'
LAMINA = PRUEBA / 'lamina_comparacion.svg'
LAMINA_SIMBOLOS = PRUEBA / 'lamina_simbolos.svg'
CARACTERES = list('ÁÉÍÓÚÜáéíóúü0123456789') + [
    '.', ',', ';', ':', '!', '¡', '?', '¿', "'", '"', '-', '(', ')', '/',
    '&', '@', '#', '%', '+', '=',
]


def aislar_zona(imagen, caja):
    """Conserva una zona de la casilla y pone el resto en blanco."""
    x1, y1, x2, y2 = caja
    resultado = np.full_like(imagen, 255)
    resultado[y1:y2, x1:x2] = imagen[y1:y2, x1:x2]
    return resultado


def componer_i_acentuada(acento_original):
    """Usa el cuerpo de la i recta elegida y la tilde escrita en la plantilla."""
    ruta_i = PROYECTO / 'salida' / 'vistas_previas' / 'prueba_letras_corregidas' / 'entradas_potrace' / 'U+0069.png'
    if not ruta_i.is_file():
        raise FileNotFoundError(f'Falta la i recta elegida: {ruta_i}')
    imagen_i = cv2.imdecode(np.frombuffer(ruta_i.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
    if imagen_i is None:
        raise ValueError('No se pudo leer la i recta elegida.')
    _, etiquetas_i, datos_i, _ = cv2.connectedComponentsWithStats((imagen_i < 128).astype(np.uint8), connectivity=8)
    cuerpo = 1 + int(np.argmax(datos_i[1:, cv2.CC_STAT_AREA]))
    bx, by, bw, bh, _ = map(int, datos_i[cuerpo])
    _, etiquetas_acento, datos_acento, _ = cv2.connectedComponentsWithStats(
        (acento_original < 128).astype(np.uint8), connectivity=8)
    candidatas = []
    for indice, (x, y, w, h, area) in enumerate(datos_acento[1:], start=1):
        if area >= 8 and y + h < 155 and 100 <= x < 200:
            candidatas.append(indice)
    if not candidatas:
        raise ValueError('No se pudo localizar la tilde de la í manuscrita.')
    acento = max(candidatas, key=lambda i: int(datos_acento[i, cv2.CC_STAT_AREA]))
    ax, ay, aw, ah, _ = map(int, datos_acento[acento])
    mascara = etiquetas_acento[ay:ay+ah, ax:ax+aw] == acento
    posicion_x = int(round(bx + bw / 2 - aw / 2 + 3))
    posicion_y = max(6, by - ah - 8)
    resultado = np.full_like(imagen_i, 255)
    resultado[etiquetas_i == cuerpo] = 0
    destino = resultado[posicion_y:posicion_y+ah, posicion_x:posicion_x+aw]
    if destino.shape != mascara.shape:
        raise ValueError('La tilde no cabe en la casilla de la í.')
    destino[mascara] = 0
    return resultado


def main():
    if len(CARACTERES) != 42 or len(set(CARACTERES)) != 42:
        raise ValueError('La lista debe contener exactamente 42 caracteres diferentes.')
    node = shutil.which('node')
    if node is None:
        raise RuntimeError('No se encontró Node.js en el PATH.')
    if not ESCANEO.is_file():
        raise FileNotFoundError(f'No se encuentra el escaneo: {ESCANEO}')
    datos = np.frombuffer(ESCANEO.read_bytes(), np.uint8)
    imagen = cv2.imdecode(datos, cv2.IMREAD_COLOR)
    if imagen is None:
        raise ValueError(f'No se pudo leer {ESCANEO}')
    if imagen.shape[:2] != (3508, 2550):
        raise ValueError('Las coordenadas requieren el escaneo original de 2550 × 3508 píxeles.')

    for carpeta in (RECORTES, ENTRADAS, VECTORES):
        carpeta.mkdir(parents=True, exist_ok=True)
    izquierda, derecha, arriba, abajo = 202, 2350, 674, 2618
    ancho, alto = (derecha - izquierda) / 6, (abajo - arriba) / 7
    trabajos = []
    for indice, caracter in enumerate(CARACTERES):
        fila, columna = divmod(indice, 6)
        x1, x2 = round(izquierda + columna * ancho), round(izquierda + (columna + 1) * ancho)
        y1, y2 = round(arriba + fila * alto), round(arriba + (fila + 1) * alto)
        casilla = imagen[y1:y2, x1:x2]
        codigo = f'U+{ord(caracter):04X}'
        original = RECORTES / f'{codigo}.png'
        entrada = ENTRADAS / f'{codigo}.png'
        vector = VECTORES / f'{codigo}.svg'
        laminas.guardar_png(original, casilla)
        if caracter in ('"', ',', '.'):
            # En estas tres casillas concretas, una zona validada conserva el
            # signo y evita la etiqueta impresa o la mancha junto a la coma.
            gris = cv2.cvtColor(casilla, cv2.COLOR_BGR2GRAY)
            _, binaria = cv2.threshold(gris, 190, 255, cv2.THRESH_BINARY)
            zonas = {'"': (50, 35, 105, 90), ',': (120, 140, 175, 215), '.': (55, 145, 95, 185)}
            limpia = aislar_zona(binaria, zonas[caracter])
        else:
            limpia = laminas.preparar(casilla)
            limpia[:85, :85] = 255  # Retira etiquetas impresas en la esquina.
        if caracter == 'í':
            # La i recta fue elegida por el usuario; conservamos su tilde real.
            limpia = componer_i_acentuada(limpia)
        if not np.any(limpia == 0):
            raise ValueError(f'No se detectó tinta en {caracter} ({codigo}).')
        laminas.guardar_png(entrada, limpia)
        trabajos.append({'caracter': caracter, 'codigo': codigo,
                         'original': str(original), 'entrada': str(entrada), 'salida': str(vector)})
    MANIFIESTO.write_text(json.dumps(trabajos, ensure_ascii=False, indent=2), encoding='utf-8')
    subprocess.run([node, str(PROYECTO / 'src' / 'trazar_lote.cjs'), str(MANIFIESTO)],
                   cwd=PROYECTO, check=True)
    laminas.LAMINA = LAMINA
    laminas.LAMINA_LETRAS = LAMINA_SIMBOLOS
    laminas.generar_lamina(trabajos)
    laminas.generar_lamina_letras(trabajos)
    # Adaptamos los títulos de las vistas compartidas con la prueba de letras.
    texto = LAMINA.read_text(encoding='utf-8').replace(
        'Mi letra: comparacion de las 54 letras', 'Mi letra: comparacion de 42 acentos, numeros y signos')
    LAMINA.write_text(texto, encoding='utf-8')
    texto = LAMINA_SIMBOLOS.read_text(encoding='utf-8').replace(
        'Mis letras - primera prueba con Potrace', 'Mis acentos, numeros y signos - primera prueba')
    LAMINA_SIMBOLOS.write_text(texto, encoding='utf-8')
    (PRUEBA / 'LEEME.txt').write_text(
        'PRIMERA PRUEBA: ACENTOS, NÚMEROS Y SIGNOS\n\n'
        'lamina_simbolos.svg: cada símbolo ampliado sobre fondo blanco.\n'
        'lamina_comparacion.svg: recortes originales y vectores lado a lado.\n'
        'vectores/: un SVG por carácter, nombrado con su código Unicode.\n'
        'entradas_potrace/: imágenes binarias utilizadas para vectorizar.\n\n'
        'Desde la raíz del proyecto, regenera estas pruebas con:\n'
        './.venv/Scripts/python.exe src/procesar_simbolos.py\n\n'
        'Las láminas y archivos de este lote se reemplazan al ejecutar de nuevo.\n'
        'Los PNG llamados vista_inicial son capturas de esta primera ejecución\n'
        'y no se actualizan automáticamente. Revisa puntos, tildes y marcas.\n\n'
        'Las comillas, la coma y el punto usan zonas verificadas en este escaneo.\n'
        'Para la í se combinó el cuerpo de la i recta con la tilde manuscrita.\n',
        encoding='utf-8',
    )
    print(f'\nPruebas generadas: {len(trabajos)} caracteres en {PRUEBA}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f'No se pudo procesar la hoja: {error}', file=sys.stderr)
        sys.exit(1)
