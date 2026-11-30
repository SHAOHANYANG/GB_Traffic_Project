# Great Britain Traffic Collision Analysis and Hotspot Forecasting

CS-GY 6513 Big Data, Fall 2026. An analysis of Department for Transport
STATS19 road collision records for England, Scotland and Wales.

The project covers historical trends, local collision patterns, road conditions,
road users and monthly hotspot forecasts. Development and team review are ongoing.
The final report will be prepared after the analysis and review are complete.

## Dashboard

Download the repository using **Code > Download ZIP**, extract it, and open
[dashboard/GB_STATS19_Dashboard.html](dashboard/GB_STATS19_Dashboard.html) in a
desktop browser. No Python installation or server is required.

The dashboard includes six views: recent trends, hotspots, conditions and road
users, historical comparisons, statistics, and forecast evaluation. Date and
local-authority filters apply to recent results; tables can be exported as CSV.
The HTML contains a fixed data snapshot and must be downloaded to run.

## Data and methods

| Component | Scope |
|---|---|
| Historical collisions | 1979-2025; 9,116,617 valid records |
| Detailed analysis | 2024-2025; 202,452 collisions |
| Linked records | 256,155 casualties and 367,462 vehicles, joined separately |
| Spatial aggregation | Fixed cells of 0.01 degrees latitude by 0.015 degrees longitude |
| Forecast evaluation | Candidates defined in 2021-2023; validation in 2024; testing in 2025 |
| Distributed processing | HDFS, Spark and Hive validation; CSV/Parquet layout benchmarks |

Data come from [DfT road safety open data](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data).
File URLs, sizes and hashes are recorded in
[metadata/source_manifest.json](metadata/source_manifest.json).

The selected trailing 12-month mean achieved a 2025 test MAE of 0.698 collisions
per candidate cell-month and a mean monthly Top-10 overlap of 39.2%. These measure
count error and hotspot agreement; they are not an overall accuracy percentage.
The January 2026 projection has not been evaluated against new observations.
Counts describe reported injury collisions, without a traffic-exposure denominator.

## Run locally

Use Python 3.12 or 3.13 from the project directory:

```sh
python -m pip install -r requirements-local.txt
python src/update_release.py --project .
python -m streamlit run app.py
```

The update command downloads the official sources, builds an isolated release,
validates it and activates it. Allow several GB of bandwidth and sufficient disk
space for source files and generated releases. Raw data and generated outputs are
excluded from Git. The Streamlit app requires these outputs; the standalone HTML
dashboard does not.

With source files already available in `data/raw/`, build to a new directory:

```sh
python src/pipeline.py data/raw data/releases/manual_build/outputs
python src/release_snapshot.py activate data/releases/active.json data/releases/manual_build/outputs data/raw/dft-road-casualty-statistics-collision-1979-latest-published-year.csv
python -m streamlit run app.py
```

The build directory must not already exist. Activation occurs only after
validation. Releases can be restored with the same activation command. Set
`GB_STATS19_RELEASE_POINTER` to use a separate release pointer.

## Validate and update

```sh
python -m unittest discover -s tests -v
node tests/check_offline.cjs dashboard/GB_STATS19_Dashboard.html
```

After rebuilding the approved data snapshot, run the data-dependent checks:

```sh
python src/validate_bundle.py outputs
python tests/check_dashboard.py
```

Check source headers or run a complete update:

```sh
python src/update_release.py --check-only
python src/update_release.py --project .
```

Header checks do not establish that file contents are unchanged. A full update
downloads and hashes the configured sources. Updates follow the manifest's final
release files; they do not automatically discover every new provisional release.

On Windows, `install_update_task.ps1` registers a weekly Sunday update at 09:00
local time. It runs in the signed-in user's session through `run_update_task.ps1`.
The computer and network must be available. Logs and source state are stored in
`data/releases/`.

## Distributed processing

`run_cluster.sh` prepares and validates the full collision file in HDFS and Spark,
checks Hive aggregates against local reference tables, and runs storage-layout
benchmarks. The script uses the project-specific external table
`sy4782_nyu_edu.gb_stats19_7b80a3a8`.

Prepare `collisions.csv`, `src/`, `sql/` and the reference files described in
[docs/DEMO.md](docs/DEMO.md), then run:

```sh
bash run_cluster.sh
# Include all four CSV/Parquet storage layouts:
GB_STATS19_LAYOUT_MATRIX=1 bash run_cluster.sh
```

## Repository structure

| Path | Contents |
|---|---|
| `app.py` | Streamlit dashboard |
| `dashboard/` | Standalone dashboard snapshot |
| `src/` | Acquisition, processing, analysis, forecasting and release scripts |
| `sql/` | Hive validation queries |
| `metadata/` | Source manifest and authority-name references |
| `tests/` | Regression and dashboard integration checks |
| `docs/` | Data definitions, implementation status and review notes |

See the [data dictionary](docs/DATA_DICTIONARY.md),
[implementation status](docs/PROPOSAL_AUDIT.md),
[demo guide](docs/DEMO.md) and
[technical review](docs/PROJECT_QUALITY_REVIEW.md) for methodological details and
remaining work. Dated execution evidence is recorded in
[docs/CHECKPOINT.md](docs/CHECKPOINT.md); referenced output files are stored locally
and must be rebuilt or obtained separately.

## Contributing

The repository is private. Send Shaohan your GitHub username to receive a
collaborator invitation. After accepting, you can commit changes or open a pull
request. See [docs/COLLABORATION.md](docs/COLLABORATION.md).

Edit the dashboard in `src/dashboard_offline.html` and `src/dashboard_offline.js`,
then regenerate the shared HTML from validated outputs:

```sh
python src/export_dashboard.py PATH_TO_VALIDATED_OUTPUTS dashboard/GB_STATS19_Dashboard.html
```

Review priorities are filter behavior, chart labels, CSV exports, interpretation
of results, and reproducibility on another machine.
