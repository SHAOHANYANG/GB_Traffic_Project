# Dashboard plotting dependency

`plotly-en.min.js` is a custom Plotly.js 2.35.2 build with scatter, bar, heatmap,
two-dimensional histogram, scattermap and densitymap traces. It uses the default
English locales and Gregorian dates. Optional calendar extensions are excluded.
The standalone export embeds this file, so no CDN is needed. Street basemap tiles
load from OpenStreetMap only when the computer is online; otherwise the dashboard
plots maps by latitude and longitude.

The upstream MIT license, Cartesian-bundle third-party notices and the MapLibre
GL JS license are retained in `LICENSE.txt`.

## Rebuild

From the repository root, install build tools in a temporary directory outside
the repository, then pass that directory to the build script:

```sh
npm install --prefix PATH_TO_BUILD_DIR --ignore-scripts --no-audit --no-fund plotly.js@2.35.2 browserify@17.0.1 terser@5.36.0
node src/vendor/build_plotly.cjs PATH_TO_BUILD_DIR
```

Regenerate the standalone dashboard with `src/export_dashboard.py` after changing
the plotting bundle. Node and npm are needed only to rebuild this dependency;
normal dashboard use and export do not require them.
