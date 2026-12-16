# Great Britain Traffic Collision Analysis and Hotspot Forecasting

CS-GY 6513 Big Data, Fall 2026. An analysis of Department for Transport
STATS19 road collision records for England, Scotland and Wales.

Historical trends, local hotspots, road conditions, road users and monthly
forecasts. See the demonstration guide for the presentation and evidence files.

## Dashboard

Download the repository using **Code > Download ZIP**, extract it, and open
[dashboard/GB_STATS19_Dashboard.html](dashboard/GB_STATS19_Dashboard.html) in a
desktop browser. No Python installation or server is required.

The dashboard includes six views: recent trends, hotspots, conditions and road
users, historical comparisons, statistics, and forecast evaluation. Date and
local-authority filters apply to recent results. The forecast map links the
national projected Top 10 to the selected grid's observed monthly history.
Tables can be exported as CSV. The layout matches the Streamlit app. Hotspot and
forecast maps show street basemaps when the computer is online; without internet
access they plot grid centres by latitude and longitude.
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

On Windows, `start_dashboard.cmd`, `update_release.cmd` and `run_update_task.ps1`
use the interpreter specified by `DASHBOARD_PYTHON` first. Otherwise they try
`.venv\Scripts\python.exe`, `D:\anaconda\python.exe`, then `python` on `PATH`.
Install the local requirements in the same environment.

The update command initializes a clean checkout or refreshes an existing one.
It downloads the official sources, builds an isolated release, validates it and
activates it. Allow sufficient disk space for source files and generated releases.
If you already have some official files, add `--seed-raw PATH_TO_SOURCES` to reuse
files that match the source manifest and download the missing inputs.
Raw data and generated outputs are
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

## Rebuild the standalone dashboard

Edit `src/dashboard_offline.html` or `src/dashboard_offline.js`, then export:

```sh
python src/export_dashboard.py PATH_TO_VALIDATED_OUTPUTS dashboard/GB_STATS19_Dashboard.html
```

Direct edits to the generated HTML will be overwritten by the next export.

## Validate and update

```sh
python -m unittest discover -s tests -v
node tests/check_offline.cjs dashboard/GB_STATS19_Dashboard.html
```

After rebuilding the approved data snapshot, run the data-dependent checks:

```sh
python src/validate_bundle.py PATH_TO_VALIDATED_OUTPUTS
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
checks Spark SQL and Hive aggregates against each other and local reference
tables, and runs storage-layout benchmarks. The Hive table `gb_stats19_7b80a3a8`
defaults to the current course user's database. Set `GB_STATS19_HIVE_DATABASE`
if your personal Hive database uses a different name.

Prepare `collisions.csv`, `src/`, `sql/` and the reference files described in
[docs/DEMO.md](docs/DEMO.md), then run:

```sh
bash run_cluster.sh
# Include all four CSV/Parquet storage layouts:
GB_STATS19_LAYOUT_MATRIX=1 bash run_cluster.sh
```

## Final project report

The final report is provided separately as `SJJ_Final_Project_Report_6513C_FA2026.pdf`
for Brightspace submission. The PDF includes code execution instructions and
screenshots of the Streamlit dashboard.

### Optional: regenerate a report draft

The commands below generate a draft for development from validated project
outputs and, when available, course-cluster evidence.

```sh
python -m pip install -r requirements-report.txt
python src/build_report.py PATH_TO_VALIDATED_OUTPUTS PATH_TO_CLUSTER_EVIDENCE report/draft
```

For a local-results draft without cluster evidence, run
`python src/build_report.py PATH_TO_VALIDATED_OUTPUTS report/draft`.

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

[Data dictionary](docs/DATA_DICTIONARY.md) | [Demo guide](docs/DEMO.md)
