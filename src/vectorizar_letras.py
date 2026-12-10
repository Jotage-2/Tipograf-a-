"""Prepara las 54 casillas de letras y crea una lámina para revisión."""

import base64
import html
import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

import cv2
import numpy as np

PROYECTO = Path(__file__).resolve().parent.parent
RECORTES = PROYECTO / "salida" / "recortes" / "letras"
PRUEBA = PROYECTO / "salida" / "vistas_previas" / "prueba_letras"
ENTRADAS = PRUEBA / "entradas_potrace"
VECTORES = PRUEBA / "vectores"
MANIFIESTO = PRUEBA / "manifiesto.json"
LAMINA = PRUEBA / "lamina_comparacion.svg"
LAMINA_LETRAS = PRUEBA / "lamina_letras.svg"
CARACTERES = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÑñ"


def cargar(ruta):
    if not ruta.is_file():
        raise FileNotFoundError(f"Falta el recorte {ruta.name}: ejecuta extraer_casillas.py")
    imagen = cv2.imdecode(np.frombuffer(ruta.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if imagen is None:
        raise ValueError(f"No se pudo leer {ruta}")
    return imagen


def preparar(imagen):
    gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
    _, binaria = cv2.threshold(gris, 190, 255, cv2.THRESH_BINARY)
    # Se excluye la etiqueta impresa, situada en la esquina superior izquierda.
    # Se conservan las partes separadas de la tinta, como puntos y tildes.
    binaria[:60, :70] = 255
    binaria[:6, :] = 255
    binaria[-6:, :] = 255
    binaria[:, :6] = 255
    binaria[:, -6:] = 255
    return binaria


def guardar_png(ruta, imagen):
    exito, datos = cv2.imencode('.png', imagen)
    if not exito:
        raise ValueError(f"No se pudo codificar {ruta.name}")
    ruta.write_bytes(datos.tobytes())


def generar_lamina(trabajos):
    # Tres columnas permiten ver cada original y su vector lado a lado.
    ancho, alto, columnas = 480, 225, 3
    filas = (len(trabajos) + columnas - 1) // columnas
    header = 95
    piezas = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho*columnas}" height="{header+alto*filas}" viewBox="0 0 {ancho*columnas} {header+alto*filas}">',
              '<rect width="100%" height="100%" fill="white"/>',
              '<text x="24" y="34" font-family="Arial,sans-serif" font-size="24" fill="#182333">Mi letra: comparacion de las 54 letras</text>',
              '<text x="24" y="62" font-family="Arial,sans-serif" font-size="14" fill="#48566a">En cada recuadro: original a la izquierda, trazado Potrace a la derecha. Revisa puntos, tildes y manchas.</text>']
    for index, trabajo in enumerate(trabajos):
        x, y = (index % columnas) * ancho, header + (index // columnas) * alto
        caracter = html.escape(trabajo['caracter'])
        original = cargar(Path(trabajo['original']))
        # Una miniatura reducida mantiene la lámina ligera sin cambiar el original.
        miniatura = cv2.resize(original, (180, 137), interpolation=cv2.INTER_AREA)
        ok, png = cv2.imencode('.png', miniatura)
        if not ok:
            raise ValueError(f"No se pudo crear la vista original de {caracter}")
        uri = base64.b64encode(png.tobytes()).decode('ascii')
        svg = ET.fromstring(Path(trabajo['salida']).read_text(encoding='utf-8'))
        viewbox = svg.attrib['viewBox']
        # Las formas de Potrace son paths; conservar fill-rule mantiene los huecos.
        paths = []
        for elemento in svg:
            if elemento.tag.endswith('path'):
                datos = html.escape(elemento.attrib['d'], quote=True)
                regla = html.escape(elemento.attrib.get('fill-rule', 'nonzero'), quote=True)
                paths.append(f'<path d="{datos}" fill="#000" fill-rule="{regla}"/>')
        if not paths:
            raise ValueError(f"El SVG de {caracter} no contiene trazos")
        piezas.extend([
            f'<rect x="{x+8}" y="{y+5}" width="{ancho-16}" height="{alto-10}" rx="6" fill="white" stroke="#cbd5e1"/>',
            f'<text x="{x+20}" y="{y+30}" font-family="Arial,sans-serif" font-weight="bold" font-size="19" fill="#182333">{caracter} - {trabajo["codigo"]}</text>',
            f'<text x="{x+55}" y="{y+51}" font-family="Arial,sans-serif" font-size="12" fill="#48566a">Original</text>',
            f'<text x="{x+285}" y="{y+51}" font-family="Arial,sans-serif" font-size="12" fill="#48566a">Vector Potrace</text>',
            f'<image x="{x+20}" y="{y+60}" width="180" height="137" href="data:image/png;base64,{uri}"/>',
            f'<svg x="{x+252}" y="{y+60}" width="180" height="137" viewBox="{viewbox}" preserveAspectRatio="none">',
            *paths, '</svg>',
        ])
    piezas.append('</svg>')
    LAMINA.write_text('\n'.join(piezas), encoding='utf-8')


def generar_lamina_letras(trabajos):
    ancho, alto, columnas, cabecera = 240, 185, 6, 92
    filas = (len(trabajos) + columnas - 1) // columnas
    piezas = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho*columnas}" height="{cabecera+alto*filas}" viewBox="0 0 {ancho*columnas} {cabecera+alto*filas}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="24" y="35" font-family="Arial,sans-serif" font-size="24" fill="#182333">Mis letras - primera prueba con Potrace</text>',
        '<text x="24" y="62" font-family="Arial,sans-serif" font-size="14" fill="#48566a">Cada muestra se amplía para revisar detalles. El tamaño final y el espaciado aún no están definidos.</text>',
    ]
    for index, trabajo in enumerate(trabajos):
        x, y = (index % columnas) * ancho, cabecera + (index // columnas) * alto
        codigo, caracter = trabajo['codigo'], html.escape(trabajo['caracter'])
        preparada = cv2.imdecode(np.frombuffer(Path(trabajo['entrada']).read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
        filas_tinta, columnas_tinta = np.where(preparada < 128)
        x0 = max(0, int(columnas_tinta.min()) - 12)
        y0 = max(0, int(filas_tinta.min()) - 12)
        x1 = min(preparada.shape[1], int(columnas_tinta.max()) + 13)
        y1 = min(preparada.shape[0], int(filas_tinta.max()) + 13)
        vector = ET.fromstring(Path(trabajo['salida']).read_text(encoding='utf-8'))
        paths = []
        for elemento in vector:
            if elemento.tag.endswith('path'):
                datos = html.escape(elemento.attrib['d'], quote=True)
                regla = html.escape(elemento.attrib.get('fill-rule', 'nonzero'), quote=True)
                paths.append(f'<path d="{datos}" fill="#000" fill-rule="{regla}"/>')
        piezas.extend([
            f'<rect x="{x+8}" y="{y+5}" width="{ancho-16}" height="{alto-10}" rx="6" fill="white" stroke="#cbd5e1"/>',
            f'<text x="{x+18}" y="{y+28}" font-family="Arial,sans-serif" font-size="15" fill="#48566a">{caracter} - {codigo}</text>',
            f'<svg x="{x+28}" y="{y+38}" width="{ancho-56}" height="{alto-55}" viewBox="{x0} {y0} {x1-x0} {y1-y0}" preserveAspectRatio="xMidYMid meet">',
            *paths, '</svg>',
        ])
    piezas.append('</svg>')
    LAMINA_LETRAS.write_text('\n'.join(piezas), encoding='utf-8')


def main():
    node = shutil.which('node')
    if node is None:
        raise RuntimeError('No se encontró Node.js en el PATH.')
    # Comprobamos primero que existan todas las entradas, antes de empezar el lote.
    for caracter in CARACTERES:
        ruta = RECORTES / f'U+{ord(caracter):04X}.png'
        if not ruta.is_file():
            raise FileNotFoundError(f'Falta {ruta.name} en {RECORTES}')
    ENTRADAS.mkdir(parents=True, exist_ok=True)
    VECTORES.mkdir(parents=True, exist_ok=True)
    trabajos = []
    for caracter in CARACTERES:
        codigo = f'U+{ord(caracter):04X}'
        original = RECORTES / f'{codigo}.png'
        entrada = ENTRADAS / f'{codigo}.png'
        vector = VECTORES / f'{codigo}.svg'
        limpia = preparar(cargar(original))
        if not np.any(limpia == 0):
            raise ValueError(f'No se detectó tinta para {caracter} ({codigo})')
        guardar_png(entrada, limpia)
        trabajos.append({'caracter': caracter, 'codigo': codigo,
                         'original': str(original), 'entrada': str(entrada), 'salida': str(vector)})
    MANIFIESTO.write_text(json.dumps(trabajos, ensure_ascii=False, indent=2), encoding='utf-8')
    subprocess.run([node, str(PROYECTO / 'src' / 'trazar_lote.cjs'), str(MANIFIESTO)],
                   cwd=PROYECTO, check=True)
    generar_lamina(trabajos)
    generar_lamina_letras(trabajos)
    (PRUEBA / 'LEEME.txt').write_text(
        'PRIMERA PRUEBA DE LAS 54 LETRAS\n\n'
        'lamina_letras.svg: letras sobre fondo blanco, ampliadas individualmente.\n'
        'lamina_comparacion.svg: cada recorte original junto a su vector.\n'
        'vectores/: un SVG por carácter, identificado por su código Unicode.\n'
        'entradas_potrace/: imágenes binarias usadas para generar los vectores.\n\n'
        'Ejecuta desde la raíz del proyecto:\n'
        './.venv/Scripts/python.exe src/vectorizar_letras.py\n\n'
        'Los archivos del lote se reemplazan al ejecutar de nuevo. Las imágenes PNG\n'
        'llamadas vista_inicial son capturas de la primera ejecución y no se actualizan\n'
        'automáticamente. Revisa motas, puntos, tildes y líneas impresas: son pruebas\n'
        'automáticas y todavía no forman una tipografía instalada.\n',
        encoding='utf-8',
    )
    print(f'\nLámina para revisar: {LAMINA}')
    print(f'Lámina de letras sobre blanco: {LAMINA_LETRAS}')
    print(f'Vectores guardados: {len(trabajos)} en {VECTORES}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, ET.ParseError) as error:
        print(f'No se pudo completar la prueba: {error}', file=sys.stderr)
        sys.exit(1)
