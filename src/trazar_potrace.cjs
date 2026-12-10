// Vectoriza una imagen usando los ajustes que elegimos para la A suavizada.
const fs = require('node:fs');

let potrace;
try {
    potrace = require('potrace');
} catch (error) {
    console.error('No se pudo cargar Potrace. Ejecuta npm ci en la carpeta del proyecto.');
    console.error(error.message);
    process.exit(1);
}

const [, , entrada, salida] = process.argv;
if (!entrada || !salida) {
    console.error('Uso: node src/trazar_potrace.cjs entrada.png salida.svg');
    process.exit(1);
}

potrace.trace(entrada, {
    threshold: 128,
    turdSize: 0,
    alphaMax: 1.2,
    optTolerance: 0.3,
    blackOnWhite: true,
    color: '#000000',
    background: 'transparent',
}, (error, svg) => {
    if (error) {
        console.error('Error al trazar la imagen:', error.message);
        process.exitCode = 1;
        return;
    }
    try {
        fs.writeFileSync(salida, svg, 'utf8');
    } catch (error) {
        console.error('Error al guardar el SVG:', error.message);
        process.exitCode = 1;
    }
});
