// Convierte cada imagen del manifiesto a SVG con los ajustes elegidos.
const fs = require('node:fs');
let potrace;
try {
    potrace = require('potrace');
} catch (error) {
    console.error('Falta Potrace: ejecuta npm ci en la carpeta del proyecto.');
    process.exit(1);
}

const manifestPath = process.argv[2];
if (!manifestPath) {
    console.error('Uso: node src/trazar_lote.cjs manifiesto.json');
    process.exit(1);
}

async function main() {
    const trabajos = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
    for (const trabajo of trabajos) {
        const svg = await new Promise((resolve, reject) => {
            potrace.trace(trabajo.entrada, {
                threshold: 128,
                turdSize: 0,
                alphaMax: 1.2,
                optTolerance: 0.3,
                blackOnWhite: true,
                color: '#000000',
                background: 'transparent',
            }, (error, resultado) => error ? reject(error) : resolve(resultado));
        });
        fs.writeFileSync(trabajo.salida, svg, 'utf8');
        console.log(`Vectorizado: ${trabajo.caracter} (${trabajo.codigo})`);
    }
}

main().catch(error => {
    console.error('Error al vectorizar:', error.message);
    process.exitCode = 1;
});
