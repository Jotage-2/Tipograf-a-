"""Vista experimental de palabras con los vectores existentes; no genera una fuente."""

import html
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import cv2
import numpy as np

PROYECTO = Path(__file__).resolve().parent.parent
PRUEBA = PROYECTO / 'salida' / 'vistas_previas' / 'prueba_letras'
VECTORES = PRUEBA / 'vectores'
ENTRADAS = PRUEBA / 'entradas_potrace'
SALIDA = PRUEBA / 'vista_palabras.svg'
FRASES = ['Hola mundo', 'mañana', 'mi letra', 'un buen plan', 'Jhandel']


def rectangulo_tinta(imagen):
    """Usa la parte principal y componentes cercanos para encuadrar el carácter."""
    mascara = (imagen < 128).astype(np.uint8)
    cantidad, _, datos, _ = cv2.connectedComponentsWithStats(mascara, connectivity=8)
    if cantidad <= 1:
        raise ValueError('No se encontró tinta')
    componentes = datos[1:]
    principal = componentes[np.argmax(componentes[:, cv2.CC_STAT_AREA])]
    x, y, w, h, _ = map(int, principal)
    seleccion = [principal]
    # Los puntos de i/j y la tilde de ñ pueden estar separados del cuerpo.
    for componente in componentes:
        cx, cy, cw, ch, area = map(int, componente)
        if area < 2:
            continue
        if cx + cw >= x - 20 and cx <= x + w + 20 and cy + ch >= y - 40 and cy <= y + h + 25:
            seleccion.append(componente)
    x0 = max(0, min(int(c[0]) for c in seleccion) - 3)
    y0 = max(0, min(int(c[1]) for c in seleccion) - 3)
    x1 = min(imagen.shape[1], max(int(c[0] + c[2]) for c in seleccion) + 3)
    y1 = min(imagen.shape[0], max(int(c[1] + c[3]) for c in seleccion) + 3)
    return x0, y0, x1-x0, y1-y0


def glifo(caracter):
    codigo = f'U+{ord(caracter):04X}'
    ruta = ENTRADAS / f'{codigo}.png'
    svg = VECTORES / f'{codigo}.svg'
    if not ruta.is_file() or not svg.is_file():
        raise FileNotFoundError(f'Falta {codigo}; ejecuta src/vectorizar_letras.py primero')
    imagen = cv2.imdecode(np.frombuffer(ruta.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
    if imagen is None:
        raise ValueError(f'No se pudo leer {ruta.name}')
    x, y, w, h = rectangulo_tinta(imagen)
    raiz = ET.fromstring(svg.read_text(encoding='utf-8'))
    paths = []
    for elemento in raiz:
        if elemento.tag.endswith('path'):
            d = html.escape(elemento.attrib['d'], quote=True)
            regla = html.escape(elemento.attrib.get('fill-rule', 'nonzero'), quote=True)
            paths.append(f'<path d="{d}" fill="#171717" fill-rule="{regla}"/>')
    if not paths:
        raise ValueError(f'El SVG {codigo} no tiene contornos')
    return (x, y, w, h), ''.join(paths)


def metricas(caracter):
    # Alturas provisionales para probar palabras, no métricas finales de fuente.
    if caracter in 'gjpqy':
        return 88, 65
    if caracter == 'ñ':
        return 85, 85
    if caracter in 'bdfhijklt':
        return 88, 88
    if caracter.isupper():
        return 100, 100
    return 65, 65


def main():
    piezas = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="925" viewBox="0 0 1200 925">',
        '<rect width="1200" height="925" fill="white"/>',
        '<text x="44" y="45" font-family="Arial,sans-serif" font-size="25" fill="#1c293a">Primeras palabras con tu letra</text>',
        '<text x="44" y="72" font-family="Arial,sans-serif" font-size="14" fill="#506178">Tamaños y espacios provisionales. Los trazos usan los vectores ya generados.</text>',
    ]
    for indice, frase in enumerate(FRASES):
        arriba = 102 + indice * 158
        baseline = arriba + 119
        piezas.append(f'<rect x="32" y="{arriba}" width="1136" height="145" rx="10" fill="#fff" stroke="#d9e1eb"/>')
        piezas.append(f'<text x="975" y="{arriba+23}" font-family="Arial,sans-serif" font-size="13" fill="#637185">{html.escape(frase)}</text>')
        piezas.append(f'<line x1="46" y1="{baseline}" x2="1150" y2="{baseline}" stroke="#e2e8f0" stroke-dasharray="4 5"/>')
        cursor = 62.0
        for caracter in frase:
            if caracter == ' ':
                cursor += 30
                continue
            (x, y, w, h), paths = glifo(caracter)
            altura, hasta_base = metricas(caracter)
            escala = altura / h
            ancho = w * escala
            top = baseline - hasta_base
            piezas.append(f'<svg x="{cursor:.2f}" y="{top:.2f}" width="{ancho:.2f}" height="{altura}" viewBox="{x} {y} {w} {h}" overflow="hidden">{paths}</svg>')
            cursor += ancho + 5
    piezas.append('</svg>')
    SALIDA.write_text('\n'.join(piezas), encoding='utf-8')
    print(f'Vista experimental: {SALIDA}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ET.ParseError) as error:
        print(f'No se pudo crear la vista: {error}', file=sys.stderr)
        sys.exit(1)
