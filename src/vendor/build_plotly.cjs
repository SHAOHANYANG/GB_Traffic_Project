'use strict';

// Build only the chart types used by the standalone dashboard.
const fs = require('node:fs');
const path = require('node:path');
const {createRequire} = require('node:module');

async function main() {
    if (process.argv.length !== 3) {
        throw new Error('Usage: node src/vendor/build_plotly.cjs PATH_TO_BUILD_DIR');
    }
    const buildDirectory = path.resolve(process.argv[2]);
    const fromBuild = createRequire(path.join(buildDirectory, 'package.json'));
    const browserify = fromBuild('browserify');
    const terser = fromBuild('terser');
    const version = fromBuild('plotly.js/package.json').version;
    if (version !== '2.35.2') throw new Error('Expected Plotly.js 2.35.2');

    const entry = path.join(buildDirectory, 'dashboard-plotly-entry.js');
    fs.writeFileSync(entry, [
        "'use strict';",
        "var Plotly = require('plotly.js/lib/core');",
        "Plotly.register([require('plotly.js/lib/bar'), require('plotly.js/lib/heatmap'), require('plotly.js/lib/histogram2d'),",
        "    require('plotly.js/lib/scattermap'), require('plotly.js/lib/densitymap')]);",
        'module.exports = Plotly;',
        ''
    ].join('\n'));

    const builder = browserify(entry, {standalone: 'Plotly'});
    // Plotly injects the map styles it needs; the separate MapLibre stylesheet is not used.
    builder.ignore(fromBuild.resolve('maplibre-gl/dist/maplibre-gl.css'));
    const source = await new Promise((resolve, reject) => {
        builder.bundle((error, buffer) => error ? reject(error) : resolve(buffer.toString('utf8')));
    });
    if (/[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]/u.test(source)) {
        throw new Error('Unexpected non-English calendar text in the plotting bundle');
    }
    const result = await terser.minify(source, {
        format: {comments: /@license|@preserve|copyright|license/i},
        compress: true,
        mangle: true
    });
    const header = '/*! Plotly.js 2.35.2 custom bundle: scatter, bar, heatmap, histogram2d, scattermap, densitymap. MIT license. See LICENSE.txt. */\n';
    fs.writeFileSync(path.join(__dirname, 'plotly-en.min.js'), header + result.code + '\n');

    const upstream = path.dirname(fromBuild.resolve('plotly.js/package.json'));
    const license = fs.readFileSync(path.join(upstream, 'LICENSE'), 'utf8');
    const notices = fs.readFileSync(path.join(upstream, 'dist/plotly-cartesian.min.js.LICENSE.txt'), 'utf8');
    const maplibre = path.dirname(fromBuild.resolve('maplibre-gl/package.json'));
    const mapNotice = fs.readFileSync(path.join(maplibre, 'LICENSE.txt'), 'utf8');
    fs.writeFileSync(path.join(__dirname, 'LICENSE.txt'), license + '\n\nUpstream Cartesian bundle notices\n\n' + notices +
        '\n\nMapLibre GL JS notice\n\n' + mapNotice);
    process.stdout.write(`Built Plotly.js ${version} for the standalone dashboard.\n`);
}

main().catch(error => {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
});
