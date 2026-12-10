"""Crea una fuente TTF de prueba con los vectores y métricas provisionales."""

import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

import pathops
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen, replayRecording
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

import probar_metricas as metricas

PROYECTO = Path(__file__).resolve().parent.parent
CARPETA_VECTORES = metricas.VECTORES
DESTINO = PROYECTO / 'salida' / 'vistas_previas' / 'fuente_prueba'
FUENTE = DESTINO / 'Jhandel_Escritura_v03.ttf'
MUESTRA = DESTINO / 'muestra_fuente_v03.png'
UPM = 1000
FACTOR = 10  # 72 unidades de la vista equivalen a 720 unidades de fuente.
LADO = metricas.ESPACIO_ENTRE_LETRAS * FACTOR / 2


def procesar_transformacion(texto):
    """La composición de tildes del proyecto usa grupos translate(x y)."""
    if not texto:
        return Transform()
    match = re.fullmatch(r'\s*translate\(\s*([-+\d.]+)[,\s]+([-+\d.]+)\s*\)\s*', texto)
    if not match:
        raise ValueError(f'Transformación SVG no compatible: {texto}')
    return Transform().translate(float(match.group(1)), float(match.group(2)))


def contornos_svg(elemento, transformacion=Transform()):
    """Recorre los grupos SVG y extrae cada contorno con su transformación."""
    transformacion = transformacion.transform(procesar_transformacion(elemento.get('transform')))
    if elemento.tag.endswith('path'):
        grabacion = RecordingPen()
        parse_path(elemento.attrib['d'], grabacion)
        actual = []
        for operacion, puntos in grabacion.value:
            if operacion == 'moveTo' and actual:
                raise ValueError('Contorno SVG sin cierre.')
            actual.append((operacion, puntos))
            if operacion in ('closePath', 'endPath'):
                yield actual, transformacion
                actual = []
        if actual:
            raise ValueError('Contorno SVG incompleto.')
    for hijo in elemento:
        yield from contornos_svg(hijo, transformacion)


def generar_glifo(caracter):
    cod = metricas.codigo(caracter)
    archivo = CARPETA_VECTORES / f'{cod}.svg'
    base, cuerpo, completa, _ = metricas.datos_glifo(caracter)
    bx0, by0, bx1, by1 = cuerpo
    gx0, gy0, gx1, gy1 = completa
    altura, proporcion = metricas.parametros(base)
    escala = altura / max(1, by1-by0) * FACTOR
    linea_base = by0 + (by1-by0) * proporcion
    # Los SVG usan Y hacia abajo; TrueType usa Y hacia arriba.
    transformacion_fuente = Transform(escala, 0, 0, -escala,
                                      LADO - bx0 * escala, linea_base * escala)
    # Los SVG de Potrace usan relleno par/impar. Normalizamos ese relleno y
    # la orientación de los contornos antes de escribir una fuente TrueType.
    trazado = pathops.Path(fillType=pathops.FillType.EVEN_ODD)
    pen_trazado = trazado.getPen()
    contornos_guardados = 0
    for contorno, transformacion_local in contornos_svg(ET.parse(archivo).getroot()):
        bounds_pen = BoundsPen(None)
        replayRecording(contorno, TransformPen(bounds_pen, transformacion_local))
        if bounds_pen.bounds is None:
            continue
        x0, y0, x1, y1 = bounds_pen.bounds
        # La vista aprobada encuadra la tinta principal y deja fuera motas lejanas.
        if x1 < gx0 or x0 > gx1 or y1 < gy0 or y0 > gy1:
            continue
        destino = TransformPen(pen_trazado, transformacion_fuente.transform(transformacion_local))
        replayRecording(contorno, destino)
        contornos_guardados += 1
    if not contornos_guardados:
        raise ValueError(f'No quedaron trazos para {caracter} ({cod}).')
    normalizado = pathops.simplify(trazado, fix_winding=True, clockwise=True)
    pen = TTGlyphPen(None)
    normalizado.draw(Cu2QuPen(pen, max_err=1.0))
    glifo = pen.glyph()
    glifo.recalcBounds(None)
    avance = round((bx1-bx0)*escala + metricas.ESPACIO_ENTRE_LETRAS*FACTOR)
    return glifo, avance


def muestra(fuente):
    frases = ['Hola, Jhandel', 'Mañana será un buen día', '¿Cómo estás?',
              '¡Qué emoción!', 'pingüino y jazmín', '0123456789']
    ancho, alto = 1500, 850
    imagen = Image.new('RGB', (ancho, alto), 'white')
    dibujo = ImageDraw.Draw(imagen)
    fuente_propia = ImageFont.truetype(str(fuente), 78)
    regular = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 21)
    etiqueta = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 15)
    dibujo.text((45, 25), 'Primera prueba de la fuente TTF', font=regular, fill='#172439')
    dibujo.text((45, 55), 'Vista provisional: altura, espacios y detalles pendientes de revisión.', font=etiqueta, fill='#526278')
    for indice, frase in enumerate(frases):
        y = 95 + indice * 122
        dibujo.rounded_rectangle((30,y,1470,y+112),radius=8,outline='#d6dfe9',width=1)
        dibujo.text((50,y+82), frase, font=fuente_propia, fill='#161616', anchor='ls')
    imagen.save(MUESTRA)


def glifo_desconocido():
    """Un marco visible para caracteres que todavía no existen en la fuente."""
    pen = TTGlyphPen(None)
    pen.moveTo((60, 0))
    pen.lineTo((60, 650))
    pen.lineTo((440, 650))
    pen.lineTo((440, 0))
    pen.closePath()
    pen.moveTo((120, 65))
    pen.lineTo((380, 65))
    pen.lineTo((380, 585))
    pen.lineTo((120, 585))
    pen.closePath()
    return pen.glyph()


def main():
    archivos = sorted(CARPETA_VECTORES.glob('U+*.svg'))
    if len(archivos) != 96:
        raise ValueError(f'Se esperaban 96 vectores y hay {len(archivos)}.')
    caracteres = [chr(int(ruta.stem[2:], 16)) for ruta in archivos]
    if len(set(caracteres)) != 96:
        raise ValueError('Los vectores contienen caracteres duplicados.')
    orden = ['.notdef', 'space'] + [f'uni{ord(c):04X}' for c in caracteres]
    constructor = FontBuilder(UPM, isTTF=True)
    constructor.setupGlyphOrder(orden)
    cmap = {32: 'space'}
    glifos = {'.notdef': glifo_desconocido(), 'space': TTGlyphPen(None).glyph()}
    anchos = {'.notdef': (500, 60), 'space': (metricas.ESPACIO_ADICIONAL_PALABRA * FACTOR, 0)}
    for caracter in caracteres:
        nombre = f'uni{ord(caracter):04X}'
        glifo, avance = generar_glifo(caracter)
        glifos[nombre] = glifo
        anchos[nombre] = (avance, glifo.xMin)
        cmap[ord(caracter)] = nombre
    constructor.setupCharacterMap(cmap)
    constructor.setupGlyf(glifos)
    constructor.setupHorizontalMetrics(anchos)
    constructor.setupHorizontalHeader(ascent=1200, descent=-400, lineGap=100)
    constructor.setupNameTable({
        'familyName': 'Jhandel Escritura 03', 'styleName': 'Regular',
        'uniqueFontIdentifier': 'Jhandel-Escritura-0.3', 'fullName': 'Jhandel Escritura 03 Regular',
        'psName': 'JhandelEscritura03-Regular', 'version': 'Version 0.3',
    })
    constructor.setupOS2(sTypoAscender=1200, sTypoDescender=-400, sTypoLineGap=100,
                         usWinAscent=1200, usWinDescent=400,
                         ulCodePageRange1=1, ulCodePageRange2=0,
                         fsSelection=0x40, fsType=0)
    constructor.setupPost()
    constructor.setupMaxp()
    DESTINO.mkdir(parents=True, exist_ok=True)
    constructor.save(FUENTE)

    # Validamos que todos los caracteres y el espacio se hayan incluido en el TTF.
    verificada = TTFont(FUENTE)
    mapa = verificada.getBestCmap()
    faltantes = [c for c in caracteres + [' '] if ord(c) not in mapa]
    if faltantes:
        raise ValueError(f'Faltan caracteres en la fuente: {faltantes}')
    verificada.close()
    muestra(FUENTE)
    (DESTINO / 'LEEME_v03.txt').write_text(
        'JHANDEL ESCRITURA 0.3\n\n'
        'Jhandel_Escritura_v03.ttf es una fuente de prueba generada desde tus vectores.\n'
        'muestra_fuente_v03.png muestra frases dibujadas con el archivo TTF real.\n'
        'Incluye 96 caracteres de las plantillas y el espacio. Es provisional:\n'
        'revisar espacios, tamaños, grosores, tildes y signos antes de la versión final.\n'
        'Declara compatibilidad con la página de código occidental de Windows.\n'
        'La fuente aún no se instala automáticamente en Windows.\n\n'
        'Para regenerar desde la raíz del proyecto:\n'
        './.venv/Scripts/python.exe src/crear_fuente.py\n', encoding='utf-8')
    print(f'Fuente generada: {FUENTE}')
    print(f'Muestra generada: {MUESTRA}')
    print(f'Comprobación: {len(caracteres)} caracteres y un espacio en el TTF.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ET.ParseError) as error:
        print(f'No se pudo crear la fuente: {error}', file=sys.stderr)
        sys.exit(1)
