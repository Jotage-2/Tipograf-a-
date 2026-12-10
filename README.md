# Mi letra a tipografía

Proyecto experimental para convertir escritura escaneada en una fuente digital mediante Python, OpenCV, Potrace y FontTools.

## Privacidad

El repositorio no incluye escaneos personales, recortes, vectores ni fuentes creadas con ellos. Las carpetas `entrada/` y `salida/` se ignoran en Git: se mantienen en tu equipo. Las plantillas vacías están en `plantillas/`.

## Estado del proyecto

El código se desarrolló para un conjunto específico de escaneos y contiene coordenadas, correcciones y parámetros ajustados a esas muestras. **Aún no es una aplicación general lista para crear automáticamente una fuente con cualquier letra.** Se necesita adaptar y validar el flujo con nuevas muestras, especialmente el tratamiento de símbolos y caracteres acentuados. No se incluyen los archivos intermedios personales que necesita el generador de fuentes actual.

## Tecnologías

Python, OpenCV, NumPy, Node.js, Potrace, FontTools, Pillow y skia-pathops.

## Estructura

- `plantillas/`: hojas vacías para imprimir.
- `src/`: scripts experimentales del procesamiento.
- `entrada/`: escaneos locales, no incluidos en Git.
- `salida/`: resultados locales, no incluidos en Git.

Las plantillas son nuevas y sus coordenadas se basan en el experimento original; su uso con nuevos escaneos aún requiere pruebas y ajustes.
