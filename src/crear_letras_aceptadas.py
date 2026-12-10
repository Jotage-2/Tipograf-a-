"""Reúne una copia del lote actual e incorpora las pruebas T y t aceptadas."""

from pathlib import Path
import shutil
import sys

PROYECTO = Path(__file__).resolve().parent.parent
VISTAS = PROYECTO / 'salida' / 'vistas_previas'
ORIGEN = VISTAS / 'prueba_letras_corregidas' / 'vectores'
RETOQUES = VISTAS / 'refinamiento_Tt'
DESTINO = VISTAS / 'letras_aceptadas' / 'vectores'
CARACTERES = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÑñ'


def main():
    fuentes = {}
    for caracter in CARACTERES:
        codigo = f'U+{ord(caracter):04X}'
        fuente = RETOQUES / f'{codigo}_local.svg' if caracter in 'Tt' else ORIGEN / f'{codigo}.svg'
        if not fuente.is_file():
            raise FileNotFoundError(f'Falta el SVG para {caracter}: {fuente}')
        fuentes[codigo] = fuente
    DESTINO.mkdir(parents=True, exist_ok=True)
    for codigo, fuente in fuentes.items():
        shutil.copyfile(fuente, DESTINO / f'{codigo}.svg')
    (DESTINO.parent / 'LEEME.txt').write_text(
        'Lote provisional aceptado por el usuario para continuar.\n'
        'Incluye la i recta de prueba_letras_corregidas y los retoques locales\n'
        'de T y t de refinamiento_Tt; las versiones previas siguen disponibles.\n'
        'El grosor, el espaciado y los posibles defectos restantes aún requieren revisión.\n\n'
        'Para reconstruir esta copia desde la raíz del proyecto:\n'
        './.venv/Scripts/python.exe src/crear_letras_aceptadas.py\n'
        'El comando reemplaza los SVG de este lote, no los originales.\n', encoding='utf-8')
    print(f'Lote provisional: {len(fuentes)} vectores en {DESTINO}')


if __name__ == '__main__':
    try:
        main()
    except OSError as error:
        print(f'No se pudo preparar el lote: {error}', file=sys.stderr)
        sys.exit(1)
