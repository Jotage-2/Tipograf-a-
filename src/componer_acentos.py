"""Compone letras acentuadas con los vectores base aceptados y sus marcas manuscritas."""

from pathlib import Path
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

import cv2
import numpy as np

import vectorizar_letras as laminas
import procesar_simbolos as simbolos

PROYECTO = Path(__file__).resolve().parent.parent
VISTAS = PROYECTO / 'salida' / 'vistas_previas'
BASES = VISTAS / 'letras_aceptadas' / 'vectores'
ENTRADAS_BASES = VISTAS / 'prueba_letras_corregidas' / 'entradas_potrace'
ENTRADAS_SIGNOS = VISTAS / 'prueba_simbolos' / 'entradas_potrace'
RECORTES_SIGNOS = PROYECTO / 'salida' / 'recortes' / 'simbolos'
RECORTES_LETRAS = PROYECTO / 'salida' / 'recortes' / 'letras'
SALIDA = VISTAS / 'acentos_compuestos'
ENTRADAS = SALIDA / 'entradas_potrace'
MARCAS = SALIDA / 'marcas'
VECTORES = SALIDA / 'vectores'

# Cada zona corresponde a la marca manuscrita en una casilla concreta.
# Formato: carácter resultante, base, (izquierda, arriba, derecha, abajo), tipo.
RECETAS = [
    ('Á', 'A', (140, 70, 175, 105), 'aguda'),
    ('É', 'E', (145, 55, 170, 90), 'aguda'),
    ('Í', 'I', (165, 75, 193, 110), 'aguda'),
    ('Ó', 'O', (162, 94, 190, 120), 'aguda'),
    ('Ú', 'U', (133, 85, 160, 118), 'aguda'),
    ('Ü', 'U', (95, 85, 140, 112), 'dieresis'),
    ('á', 'a', (153, 92, 186, 125), 'aguda'),
    ('é', 'e', (140, 105, 170, 135), 'aguda'),
    ('í', 'i', (95, 112, 119, 140), 'aguda'),
    ('ó', 'o', (138, 124, 172, 148), 'aguda'),
    ('ú', 'u', (75, 124, 105, 150), 'aguda'),
    ('ü', 'u', (80, 140, 125, 162), 'dieresis'),
    ('Ñ', 'N', (55, 108, 96, 135), 'virgulilla'),
    ('ñ', 'n', (45, 122, 80, 141), 'virgulilla'),
]


def codigo(c):
    return f'U+{ord(c):04X}'


def leer_imagen(ruta):
    if not ruta.is_file():
        raise FileNotFoundError(f'No se encuentra {ruta}')
    imagen = cv2.imdecode(np.frombuffer(ruta.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
    if imagen is None:
        raise ValueError(f'No se pudo leer {ruta}')
    return imagen


def componentes(imagen):
    _, etiquetas, datos, _ = cv2.connectedComponentsWithStats(
        (imagen < 128).astype(np.uint8), connectivity=8)
    if len(datos) <= 1:
        raise ValueError('La muestra no tiene tinta reconocible.')
    return etiquetas, datos


def caja_base(imagen, solo_principal=False):
    etiquetas, datos = componentes(imagen)
    principal = 1 + int(np.argmax(datos[1:, cv2.CC_STAT_AREA]))
    x, y, w, h, _ = map(int, datos[principal])
    elegidos = [principal]
    if not solo_principal:
        for indice, (cx, cy, cw, ch, area) in enumerate(datos[1:], start=1):
            if indice == principal or area < 8:
                continue
            if cx+cw >= x-20 and cx <= x+w+20 and cy+ch >= y-35 and cy <= y+h+20:
                elegidos.append(indice)
    bx = min(int(datos[i, cv2.CC_STAT_LEFT]) for i in elegidos)
    by = min(int(datos[i, cv2.CC_STAT_TOP]) for i in elegidos)
    ex = max(int(datos[i, cv2.CC_STAT_LEFT] + datos[i, cv2.CC_STAT_WIDTH]) for i in elegidos)
    ey = max(int(datos[i, cv2.CC_STAT_TOP] + datos[i, cv2.CC_STAT_HEIGHT]) for i in elegidos)
    return (bx, by, ex, ey), etiquetas, principal


def paths_de(ruta):
    raiz = ET.fromstring(ruta.read_text(encoding='utf-8'))
    paths = [elemento for elemento in raiz if elemento.tag.endswith('path')]
    if not paths:
        raise ValueError(f'El SVG no contiene trazos: {ruta}')
    return raiz, paths


def main():
    node = shutil.which('node')
    if node is None:
        raise RuntimeError('No se encontró Node.js.')
    for carpeta in (ENTRADAS, MARCAS, VECTORES):
        carpeta.mkdir(parents=True, exist_ok=True)

    trabajos_marcas, datos_recetas = [], []
    # Para la í se reutiliza la i recta, suprimiendo solo su punto original.
    imagen_i = leer_imagen(ENTRADAS_BASES / 'U+0069.png')
    _, etiquetas_i, componente_i = caja_base(imagen_i, solo_principal=True)
    i_sin_punto = np.full_like(imagen_i, 255)
    i_sin_punto[etiquetas_i == componente_i] = 0
    ruta_i_png = MARCAS / 'U+0069_sin_punto.png'
    ruta_i_svg = MARCAS / 'U+0069_sin_punto.svg'
    laminas.guardar_png(ruta_i_png, i_sin_punto)
    trabajos_marcas.append({'caracter': 'i sin punto', 'codigo': 'U+0069',
                            'entrada': str(ruta_i_png), 'salida': str(ruta_i_svg)})

    for caracter, base, caja, tipo in RECETAS:
        cod = codigo(caracter)
        letra = leer_imagen(ENTRADAS_BASES / f'{codigo(base)}.png')
        origen = ENTRADAS_BASES if caracter in 'Ññ' else ENTRADAS_SIGNOS
        imagen_marca = leer_imagen(origen / f'{cod}.png')
        x1, y1, x2, y2 = caja
        marca = np.full_like(imagen_marca, 255)
        marca[y1:y2, x1:x2] = imagen_marca[y1:y2, x1:x2]
        filas, columnas = np.where(marca < 128)
        if filas.size < 4:
            raise ValueError(f'No se encontró la marca manuscrita de {caracter}.')
        marca_png = MARCAS / f'{cod}_marca.png'
        marca_svg = MARCAS / f'{cod}_marca.svg'
        laminas.guardar_png(marca_png, marca)
        trabajos_marcas.append({'caracter': caracter, 'codigo': cod,
                                'entrada': str(marca_png), 'salida': str(marca_svg)})
        datos_recetas.append((caracter, base, tipo, letra, marca, marca_svg))

    manifest = SALIDA / 'manifiesto_marcas.json'
    manifest.write_text(json.dumps(trabajos_marcas, ensure_ascii=False, indent=2), encoding='utf-8')
    subprocess.run([node, str(PROYECTO / 'src' / 'trazar_lote.cjs'), str(manifest)],
                   cwd=PROYECTO, check=True)

    trabajos = []
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    ns = '{http://www.w3.org/2000/svg}'
    for caracter, base, tipo, imagen_base, marca, marca_svg in datos_recetas:
        cod = codigo(caracter)
        if base == 'i':
            imagen_base = i_sin_punto
        (bx, by, ex, ey), _, _ = caja_base(imagen_base, solo_principal=(base == 'i'))
        ys, xs = np.where(marca < 128)
        mx0, mx1, my1 = int(xs.min()), int(xs.max()) + 1, int(ys.max()) + 1
        # Tilde levemente a la derecha; diéresis y virgulilla centradas.
        desplazamiento = (ex - bx) * 0.08 if tipo == 'aguda' else 0
        dx = int(round((bx + ex) / 2 + desplazamiento - (mx0 + mx1) / 2))
        dy = int(round(by - 8 - my1))
        transformacion = np.float32([[1, 0, dx], [0, 1, dy]])
        desplazada = cv2.warpAffine(marca, transformacion,
                                    (imagen_base.shape[1], imagen_base.shape[0]),
                                    flags=cv2.INTER_NEAREST, borderValue=255)
        compuesta = cv2.min(imagen_base, desplazada)
        entrada = ENTRADAS / f'{cod}.png'
        laminas.guardar_png(entrada, compuesta)

        ruta_base = ruta_i_svg if base == 'i' else BASES / f'{codigo(base)}.svg'
        raiz_base, paths_base = paths_de(ruta_base)
        _, paths_marca = paths_de(marca_svg)
        raiz = ET.Element(ns + 'svg', {'width': raiz_base.attrib['width'],
                                      'height': raiz_base.attrib['height'],
                                      'viewBox': raiz_base.attrib['viewBox'], 'version': '1.1'})
        for path in paths_base:
            raiz.append(path)
        grupo = ET.SubElement(raiz, ns + 'g', {'transform': f'translate({dx} {dy})'})
        for path in paths_marca:
            grupo.append(path)
        vector = VECTORES / f'{cod}.svg'
        ET.ElementTree(raiz).write(vector, encoding='utf-8', xml_declaration=True)

        original = (RECORTES_LETRAS if caracter in 'Ññ' else RECORTES_SIGNOS) / f'{cod}.png'
        trabajos.append({'caracter': caracter, 'base': base, 'codigo': cod,
                         'original': str(original), 'entrada': str(entrada), 'salida': str(vector),
                         'desplazamiento_marca': [dx, dy]})
        print(f'{caracter}: base {base}, marca {tipo}, desplazamiento {dx}, {dy}')

    (SALIDA / 'manifiesto.json').write_text(json.dumps(trabajos, ensure_ascii=False, indent=2), encoding='utf-8')
    # Vista comparativa adaptada: el generador anterior no admite grupos SVG.
    generar_vista(trabajos)
    crear_conjunto_provisional(trabajos)
    (SALIDA / 'LEEME.txt').write_text(
        'PRUEBA: LETRAS BASE CON MARCAS MANUSCRITAS\n\n'
        'Cada carácter reutiliza el vector de su letra base aceptada; la marca\n'
        'se extrae de la muestra manuscrita y se coloca sobre la base.\n'
        'En la í se quita el punto de la i antes de añadir la tilde.\n'
        'Incluye diéresis en ü/Ü y virgulilla en ñ/Ñ para mantener coherencia.\n'
        'vista_acentos.svg compara cada base con su resultado.\n'
        'conjunto_provisional/vectores contiene 96 letras y símbolos para continuar.\n'
        'Desde la raíz: ./.venv/Scripts/python.exe src/componer_acentos.py\n'
        'Los SVG anteriores permanecen intactos. El resultado requiere revisión visual.\n', encoding='utf-8')
    print(f'\nGeneradas {len(trabajos)} letras compuestas en {SALIDA}')


def crear_conjunto_provisional(trabajos):
    compuestos = {t['caracter']: Path(t['salida']) for t in trabajos}
    caracteres = list('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÑñ') + simbolos.CARACTERES
    if len(caracteres) != 96 or len(set(caracteres)) != 96:
        raise ValueError('El conjunto provisional debería tener 96 caracteres diferentes.')
    fuentes = []
    for caracter in caracteres:
        cod = codigo(caracter)
        if caracter in compuestos:
            fuente = compuestos[caracter]
        elif caracter in simbolos.CARACTERES:
            fuente = VISTAS / 'prueba_simbolos' / 'vectores' / f'{cod}.svg'
        else:
            fuente = BASES / f'{cod}.svg'
        if not fuente.is_file():
            raise FileNotFoundError(f'Falta el vector de {caracter}: {fuente}')
        fuentes.append((caracter, fuente))
    destino = SALIDA / 'conjunto_provisional' / 'vectores'
    destino.mkdir(parents=True, exist_ok=True)
    for caracter, fuente in fuentes:
        shutil.copyfile(fuente, destino / f'{codigo(caracter)}.svg')
    (destino.parent / 'LEEME.txt').write_text(
        'Conjunto provisional de 96 letras y símbolos.\n'
        'Las letras con tildes, diéresis y virgulillas son composiciones nuevas.\n'
        'Incluye la i recta y los retoques de T y t previamente elegidos.\n'
        'Requiere revisar marcas, grosor, alineación y espaciado antes de crear la fuente.\n',
        encoding='utf-8',
    )


def generar_vista(trabajos):
    # Cada tarjeta muestra la letra base y la composición sin deformar sus proporciones.
    ancho, alto, columnas, cabecera = 360, 190, 4, 88
    filas = (len(trabajos) + columnas - 1) // columnas
    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho*columnas}" height="{cabecera+alto*filas}" viewBox="0 0 {ancho*columnas} {cabecera+alto*filas}">',
              '<rect width="100%" height="100%" fill="white"/>',
              '<text x="22" y="35" font-family="Arial,sans-serif" font-size="23" fill="#182333">Letras base con tildes y marcas manuscritas</text>',
              '<text x="22" y="60" font-family="Arial,sans-serif" font-size="13" fill="#48566a">Cada tarjeta: letra base a la izquierda y composición a la derecha, a la misma escala.</text>']
    for indice, trabajo in enumerate(trabajos):
        x, y = indice % columnas * ancho, cabecera + indice // columnas * alto
        base = trabajo['base']
        # Para la comparación mostramos la i completa con punto, como se escribirá normalmente.
        base_img = leer_imagen(ENTRADAS_BASES / f'{codigo(base)}.png')
        base_caja, _, _ = caja_base(base_img)
        bx, by, ex, ey = base_caja
        # Hacer render de las rutas como SVG anidado conserva sus curvas originales.
        _, paths_base = paths_de(BASES / f'{codigo(base)}.svg')
        base_markup = ''.join(ET.tostring(p, encoding='unicode') for p in paths_base)
        comp_img = leer_imagen(Path(trabajo['entrada']))
        (cx, cy, ce, cb), _, _ = caja_base(comp_img)
        # La marca puede estar separada; ampliamos la caja vertical hacia arriba.
        ys, xs = np.where(comp_img < 128)
        near = (xs >= cx-25) & (xs <= ce+25) & (ys <= cb+5) & (ys >= max(0, cy-60))
        if np.any(near):
            cx = max(0, min(cx, int(xs[near].min())) - 8)
            cy = max(0, min(cy, int(ys[near].min())) - 8)
            ce = min(comp_img.shape[1], max(ce, int(xs[near].max())+1) + 8)
            cb = min(comp_img.shape[0], cb + 8)
        else:
            cx, cy, ce, cb = max(0,cx-8), max(0,cy-8), min(comp_img.shape[1],ce+8), min(comp_img.shape[0],cb+8)
        bx, by, ex, ey = max(0,bx-8), max(0,by-8), min(base_img.shape[1],ex+8), min(base_img.shape[0],ey+8)
        # El mismo encuadre en ambos lados permite comparar la base sin cambios de escala.
        vista_x, vista_y = min(bx, cx), min(by, cy)
        vista_fin_x, vista_fin_y = max(ex, ce), max(ey, cb)
        vista = f'{vista_x} {vista_y} {vista_fin_x-vista_x} {vista_fin_y-vista_y}'
        vector_data = Path(trabajo['salida']).read_bytes()
        # Un SVG anidado conserva el grupo que desplaza la marca.
        composite_root = ET.fromstring(vector_data)
        composite_markup = ''.join(ET.tostring(p, encoding='unicode') for p in composite_root)
        partes.extend([
            f'<rect x="{x+6}" y="{y+5}" width="{ancho-12}" height="{alto-10}" rx="6" fill="white" stroke="#cbd5e1"/>',
            f'<text x="{x+18}" y="{y+28}" font-family="Arial,sans-serif" font-size="18" fill="#182333">{base} → {trabajo["caracter"]}</text>',
            f'<text x="{x+40}" y="{y+47}" font-family="Arial,sans-serif" font-size="11" fill="#48566a">Base</text>',
            f'<text x="{x+230}" y="{y+47}" font-family="Arial,sans-serif" font-size="11" fill="#48566a">Compuesta</text>',
            f'<svg x="{x+20}" y="{y+52}" width="135" height="120" viewBox="{vista}" preserveAspectRatio="xMidYMid meet">{base_markup}</svg>',
            f'<svg x="{x+200}" y="{y+52}" width="135" height="120" viewBox="{vista}" preserveAspectRatio="xMidYMid meet">{composite_markup}</svg>',
        ])
    partes.append('</svg>')
    (SALIDA / 'vista_acentos.svg').write_text('\n'.join(partes), encoding='utf-8')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, ET.ParseError) as error:
        print(f'No se pudo componer la prueba: {error}', file=sys.stderr)
        sys.exit(1)
