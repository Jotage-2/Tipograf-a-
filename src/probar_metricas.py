"""Vista experimental de frases con las letras y símbolos elegidos."""

from functools import lru_cache
import html
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import cv2
import numpy as np

PROYECTO = Path(__file__).resolve().parent.parent
VISTAS = PROYECTO / 'salida' / 'vistas_previas'
COMPUESTOS = VISTAS / 'acentos_compuestos'
VECTORES = COMPUESTOS / 'conjunto_provisional' / 'vectores'
LETRAS = VISTAS / 'prueba_letras_corregidas' / 'entradas_potrace'
SIGNOS = VISTAS / 'prueba_simbolos' / 'entradas_potrace'
ENTRADAS_COMPUESTAS = COMPUESTOS / 'entradas_potrace'
RETOQUES = VISTAS / 'refinamiento_Tt'
SALIDA = VISTAS / 'prueba_metricas'

FRASES = [
    'Hola, Jhandel',
    'Mañana será un buen día',
    '¿Cómo estás?',
    '¡Qué emoción!',
    'pingüino y jazmín',
    '0123456789',
]
BASES = dict(zip('ÁÉÍÓÚÜáéíóúüÑñ', 'AEIOUUaeiouuNn'))
ASCENDENTES = set('bdfhklt')
DESCENDENTES = set('gjpqy')
ESPACIO_ENTRE_LETRAS = 5
ESPACIO_ADICIONAL_PALABRA = 31


def codigo(caracter):
    return f'U+{ord(caracter):04X}'


def leer_binaria(ruta):
    if not ruta.is_file():
        raise FileNotFoundError(f'No se encuentra la muestra {ruta}')
    imagen = cv2.imdecode(np.frombuffer(ruta.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
    if imagen is None:
        raise ValueError(f'No se puede leer {ruta}')
    return imagen


def ruta_entrada(caracter):
    cod = codigo(caracter)
    if caracter in BASES:
        return ENTRADAS_COMPUESTAS / f'{cod}.png'
    if caracter in 'Tt':
        return RETOQUES / f'{cod}_local.png'
    if ('A' <= caracter <= 'Z') or ('a' <= caracter <= 'z'):
        return LETRAS / f'{cod}.png'
    return SIGNOS / f'{cod}.png'


def caja(imagen, *, solo_principal=False):
    """Encuadra la tinta principal y componentes cercanos, como puntos y tildes."""
    _, _, regiones, _ = cv2.connectedComponentsWithStats((imagen < 128).astype(np.uint8), connectivity=8)
    if len(regiones) <= 1:
        raise ValueError('La imagen no contiene tinta reconocible.')
    principal = regiones[1 + int(np.argmax(regiones[1:, cv2.CC_STAT_AREA]))]
    x, y, ancho, alto, area_principal = map(int, principal)
    elegidas = [principal]
    if not solo_principal:
        for region in regiones[1:]:
            rx, ry, rw, rh, area = map(int, region)
            if area < 3:
                continue
            if rx+rw >= x-25 and rx <= x+ancho+25 and ry+rh >= y-70 and ry <= y+alto+35:
                elegidas.append(region)
    x0 = max(0, min(int(r[0]) for r in elegidas)-3)
    y0 = max(0, min(int(r[1]) for r in elegidas)-3)
    x1 = min(imagen.shape[1], max(int(r[0]+r[2]) for r in elegidas)+3)
    y1 = min(imagen.shape[0], max(int(r[1]+r[3]) for r in elegidas)+3)
    return x0, y0, x1, y1


@lru_cache(maxsize=None)
def datos_glifo(caracter):
    cod = codigo(caracter)
    ruta_svg = VECTORES / f'{cod}.svg'
    if not ruta_svg.is_file():
        raise FileNotFoundError(f'Falta el vector {cod}.')
    base = BASES.get(caracter, caracter)
    mascara_base = leer_binaria(ruta_entrada(base))
    # El punto de la i no debe determinar el tamaño del cuerpo.
    caja_cuerpo = caja(mascara_base, solo_principal=(base == 'i'))
    mascara = leer_binaria(ruta_entrada(caracter))
    caja_completa = caja(mascara)
    raiz = ET.fromstring(ruta_svg.read_text(encoding='utf-8'))
    elementos = ''.join(ET.tostring(nodo, encoding='unicode') for nodo in raiz)
    if not elementos:
        raise ValueError(f'El vector de {caracter} está vacío.')
    return base, caja_cuerpo, caja_completa, elementos


def parametros(base):
    """Devuelve altura del cuerpo y posición de su línea base, en proporción."""
    if base in '.,;:':
        return 11 if base in '.,' else 29, 0.85 if base in ',;' else 1.0
    if base in '¿?¡!()':
        return 67, 1.0
    if base in "\"'":
        return 16, 3.6  # Se sitúa cerca de la parte superior del texto.
    if base == '-':
        return 6, 4.0
    if base in DESCENDENTES:
        return 72, 0.74
    if base == 't':
        return 62, 1.0
    if base.isupper() or base.isdigit() or base in ASCENDENTES:
        return 72, 1.0
    return 49, 1.0


def crear_vista():
    ancho = 1600
    margen_superior = 96
    alto_fila = 160
    alto = margen_superior + len(FRASES) * alto_fila + 28
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}">',
        f'<rect width="{ancho}" height="{alto}" fill="#fff"/>',
        '<text x="42" y="40" font-family="Arial,sans-serif" font-size="25" fill="#182333">Prueba de alturas y alineación</text>',
        '<text x="42" y="68" font-family="Arial,sans-serif" font-size="14" fill="#536278">Vista experimental con tus vectores: las líneas sirven para evaluar altura y espaciado.</text>',
    ]
    for indice, frase in enumerate(FRASES):
        arriba = margen_superior + indice * alto_fila
        base_y = arriba + 112
        partes.append(f'<rect x="28" y="{arriba}" width="1544" height="148" rx="8" fill="#fff" stroke="#d5dfe9"/>')
        partes.append(f'<text x="1380" y="{arriba+24}" font-family="Arial,sans-serif" font-size="12" fill="#6a7786">{html.escape(frase)}</text>')
        # La línea azul representa dónde se apoyan las letras.
        partes.append(f'<line x1="48" y1="{base_y}" x2="1550" y2="{base_y}" stroke="#aebdcc" stroke-dasharray="4 4"/>')
        cursor = 56.0
        for caracter in frase:
            if caracter == ' ':
                cursor += ESPACIO_ADICIONAL_PALABRA
                continue
            base, cuerpo, completa, elementos = datos_glifo(caracter)
            bx0, by0, bx1, by1 = cuerpo
            gx0, gy0, gx1, gy1 = completa
            altura, proporcion_base = parametros(base)
            escala = altura / max(1, by1-by0)
            base_fuente = by0 + (by1-by0)*proporcion_base
            ancho_vector = (gx1-gx0)*escala
            alto_vector = (gy1-gy0)*escala
            posicion_x = cursor + (gx0-bx0)*escala
            posicion_y = base_y + (gy0-base_fuente)*escala
            partes.append(f'<svg x="{posicion_x:.2f}" y="{posicion_y:.2f}" width="{ancho_vector:.2f}" height="{alto_vector:.2f}" viewBox="{gx0} {gy0} {gx1-gx0} {gy1-gy0}" overflow="hidden">{elementos}</svg>')
            cursor += (bx1-bx0)*escala + ESPACIO_ENTRE_LETRAS
        if cursor > 1340:
            raise ValueError(f'La frase no cabe en la lámina: {frase}')
    partes.append('</svg>')
    SALIDA.mkdir(parents=True, exist_ok=True)
    salida = SALIDA / 'vista_frases.svg'
    salida.write_text('\n'.join(partes), encoding='utf-8')
    (SALIDA / 'LEEME.txt').write_text(
        'PRUEBA DE ALTURAS Y ALINEACIÓN\n\n'
        'vista_frases.svg usa el conjunto provisional, incluidas las letras\n'
        'acentuadas compuestas y las T/t retocadas. Las alturas, posiciones\n'
        'y espacios son aproximaciones para evaluar, no métricas definitivas.\n'
        'La vista encuadra cada letra y puede excluir motas alejadas: revisar\n'
        'también las láminas individuales antes de crear la fuente.\n\n'
        'Para modificar las frases, cambia FRASES en src/probar_metricas.py y ejecuta:\n'
        './.venv/Scripts/python.exe src/probar_metricas.py\n'
        'Se regenera el SVG. El PNG vista_inicial es una captura estática.\n', encoding='utf-8')
    print(f'Vista generada: {salida}')


if __name__ == '__main__':
    try:
        crear_vista()
    except (OSError, ValueError, ET.ParseError) as error:
        print(f'No se pudo generar la vista: {error}', file=sys.stderr)
        sys.exit(1)
