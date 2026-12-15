# Dashboard demonstration guide

## Preparation

Download and extract the repository, then open
`dashboard/GB_STATS19_Dashboard.html` in a desktop browser. The file contains the
data and plotting library and supports local filtering and CSV exports.

For the Streamlit version, install `requirements-local.txt`, build the outputs as
described in the README, and run:

```sh
python -m streamlit run app.py
```

The Streamlit map can use an online basemap. Disable **Use online basemap** for an
offline coordinate plot. The standalone HTML uses longitude and latitude plots.

## Demonstration sequence

| View | Demonstration and interpretation |
|---|---|
| Recent trend | Start with Great Britain: 202,452 collisions in 2024-2025. Select Westminster (`E09000033`), 2025-01-01 to 2025-03-31: 235 collisions. Dates include both endpoints. |
| Hotspots | Show concentration, Top 10 and a selected cell's monthly series. Authority changes update the ranking and series. Annual comparisons use 2024 and 2025, with count and coverage requirements. |
| Conditions and users | Change weather, lighting and road-surface categories. Check counts, severity denominators and intervals. Distinguish people, vehicles and collisions. Export a CSV. |
| Historical comparisons | Select Liverpool (`E08000012`) and 1979–2025 in the sidebar. Check 90,801 collisions, 47 observed years and the 1993 peak. Narrow to 2024–2025 for 1,694 collisions. Switch back to Recent trend to check that recent dates are unchanged. |
| Statistics | Show shares and Wilson intervals for the selected scope, then the fixed two-year, month-adjusted comparison. A raw rural increase is not a confirmed significant trend. |
| Forecast evaluation | Explain 2021-2023 candidate selection, 2024 validation and 2025 testing. Select a projected map marker and check the rank and observed monthly history. Download the projection. The trailing 12-month mean has MAE 0.698 and mean Top-10 overlap 39.17%. The January 2026 projection is unverified. |

Historical years apply to the annual totals and road charts. The separate recent
dates control trends, hotspots and recent detail. Fixed-period comparisons use
the periods in their captions. The optional national comparison indexes each
series to 100 in the first observed year for that area.

A modern code includes an earlier series only when exactly one legacy and one
modern code share the same official name and the periods are consecutive.
Liverpool uses `legacy:91` through 1993 and `E08000012` from 1994. These are
reported areas with potentially different boundaries. Enable **Include historical
codes** to inspect an older code on its own. Missing years are left blank.

In the recent national view, 202,450 collisions have usable coordinates; two are
excluded from maps. Historical records without usable coordinates remain in
nonspatial totals. The leading recent grid cell contains 303 collisions.

Rural reported counts increased 2.24%; urban counts decreased 0.23%. These lack a
travel-exposure denominator. In sparse cells, the zero forecast can have lower
MAE than the selected method. Top-10 overlap is not overall prediction accuracy,
and the January 2026 projection is not a current real-time forecast.

Download a filtered table and compare its counts, dates, authority and source
hash with the dashboard. Rankings, cell histories and exports should share the
same recent filters.

## Distributed processing evidence

For the local evidence package, show
`outputs/course_cluster/cluster_validation.json` and
`outputs/course_cluster/layout_benchmark/runs.csv`. These are generated artifacts
and are not included in Git. The HDFS/Spark/Hive checks processed the full
1.53 GB collision file. The layout experiment has 48 executions including warmup;
compare equivalent query results before discussing timings.

To reproduce the cluster workflow, place `collisions.csv`, `run_cluster.sh`,
`src/` and `sql/` in the course account's project directory. Copy
`data_quality.json`, `tables/national_month.csv` and `tables/authority_month.csv`
from the validated local release into the cluster's `reference/` directory
under their original filenames. Run `bash run_cluster.sh` and set
`GB_STATS19_LAYOUT_MATRIX=1` to include all four storage layouts.

The new cluster run includes `spark_month.tsv` and `spark_authority.tsv`
alongside the corresponding Hive output and validation JSON. The script
requires matching grouped values before creating the evidence archive.

## Presentation timing and handoff

| Time | Presenter | Evidence to show |
|---|---|---|
| 0:00–4:00 | Data engineering | Show the source manifest, quality JSON, year/month Parquet layout, cluster comparison and one benchmark result. |
| 4:00–9:00 | Data analytics | Show the historic series, Westminster filter, hotspot selection and a road-user or severity result. State the denominator and date scope. |
| 9:00–13:00 | Forecast and dashboard | Explain chronological splits and baselines, select a projected hotspot, show its historical curve and export CSV. |
| 13:00–15:00 | Team | Summarize limits and leave time for questions within the assigned slot. |

For handoff, share the validated outputs directory and the course cluster
evidence archive. The prepared collision Parquet is under `prepared/`.
The recent collision, casualty and vehicle Parquet files, codebook and analytical
tables are under `tables/`. Use `figures/` for static figures and `models/` for
the evaluation protocol, scores, predictions and projection.

If a Spark client remains open after writing results, first check the final YARN
status, result files and Parquet `_SUCCESS`. Continue only after YARN confirms
success; do not overwrite completed outputs by rerunning preparation blindly.

## Review status

Streamlit browser checks on November 26 covered all six views, the online map,
combined filters, cell selection and CSV download. On November 29, the standalone
export passed headless Chrome checks for all six tabs, four chart types, the
Westminster date filter and CSV download. Its data integration check and all
eight regression tests also passed. These checks do not establish that every
subsequent export has passed review on each teammate's machine.

Review the current standalone file on the machines intended for the demo.
Static fallbacks in the local evidence package include
`outputs/figures/gb_annual_collisions.png` and
`outputs/tables/hotspot_top10.csv`. Confirm the date, duration and required
materials against the instructor's final announcement.
