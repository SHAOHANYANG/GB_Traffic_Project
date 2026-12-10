# Implementation status against the approved proposal

## December 10, 2026 follow-up

- Objectives 1 and 2. A clean checkout can initialize the release before any
  quality report exists. The six approved source files were verified by hash,
  and the complete local rebuild and activation retained 9,116,617 collisions.
- Objectives 3–8. Local SQL matched all 564 national months. Bundle checks
  reconciled recent detail, mapped totals, supplement keys and the frozen
  forecast protocol. The recent and evaluation windows remain fixed for the
  approved study.
- Objective 9. Streamlit and the standalone dashboard link the projected
  Top 10 to each grid's observed monthly history. Streamlit AppTest and
  headless Chrome checks covered the dashboard, including selection in
  the forecast view.
- Objective 10. The cluster workflow now materializes equivalent national and
  authority-month Spark SQL and Hive outputs for direct comparison. This
  revision of the runner still needs a course-cluster execution. The
  November validation and benchmark records describe earlier runs.
- The report generator produces a team review draft from validated local data
  and marks the cluster evidence gap when the original result package is
  unavailable. The demo guide maps the team handoff and 15-minute presentation.

## November 29, 2026 baseline review

Reviewed November 29, 2026. Scope:
[approved proposal submitted October 27](approved_proposal_2026-10-27.pdf),
*Great Britain Traffic Collision Analysis and Hotspot Forecasting*. Instructor
feedback on November 4 approved the revision. The earlier NYC proposal draft is
outside this implementation baseline.

## Current status

The ten core objectives have implementations and retained execution evidence.
Project development, team review and final delivery remain in progress. Report
preparation is deferred; the earlier Word/PDF drafts were removed from the
current shared branch and retained locally.

The source download, scheduled update and Streamlit browser checks that were
blocked on November 25 passed on November 26. The scheduled source update on
November 29 completed with status `unchanged`. The project was published to the
private repository `SHAOHANYANG/GB_Traffic_Project` on November 29, preserving
both local and pre-existing remote history. Collaborator invitations await the
two teammates' GitHub usernames.

## Objectives and evidence

Paths to tables and models below are relative to `outputs/tables/` and
`outputs/models/` unless specified. Raw sources and generated evidence are excluded
from Git; a fresh clone must rebuild them or obtain the local evidence package.

| Objective | Implementation and verified result | Evidence |
|---|---|---|
| 1. Full acquisition and cleaning | 9,116,625 source rows; eight invalid-date exclusions; 9,116,617 unique, dated collisions. Coordinates are not required for nonspatial analysis. | `metadata/source_manifest.json`, `src/local_prepare.py`, `outputs/data_quality.json` |
| 2. Data quality and synchronization | Header checks, full downloads and hashes, revision comparisons, isolated builds, lock, validation, atomic activation and failure retention. Actual downloads, rebuild and Windows task execution succeeded. | `src/update_release.py`, `src/release_snapshot.py`, `src/pipeline.py`, `data/releases/source_state.json`, `outputs/operational_status.json` |
| 3. Temporal and regional analysis | 1979-2025 national, authority, urban/rural and road-type summaries; recent monthly, weekday and hourly counts; severity shares and adjustment coverage. All 564 national months reconcile. | `national_month.csv`, `authority_month.csv`, `road_context_year_decoded.csv`, `authority_day_hour.csv` |
| 4. Hotspot identification | Fixed cells, national/local Top 10, selected-cell monthly series, concentration plots and CSV exports. Recent data contain 202,450 usable coordinates; the leading national cell has 303 collisions. | `src/analysis.py`, `app.py`, hotspot tables |
| 5. Hotspot change | Matched cell-month comparisons, persistent Top 10, minimum-count rules and coverage flags. Incomplete authority periods do not receive definite trend labels. | `hotspot_changes.csv`, `regional_month.csv`, `regional_yoy.csv` |
| 6. Conditions and road users | Weather, lighting, surface conditions, casualty severity, pedestrians, cyclists and vehicle categories share recent filters. Separate joins matched 256,155 casualties and 367,462 vehicles without duplicate keys or unmatched records. | Three `dashboard_*.parquet` detail tables and join-quality audit |
| 7. Statistical methods | Severity associations and Cramer's V, Wilson intervals, Poisson year effects controlling month and observed days, extra-Poisson correction, and BH/BY multiple-comparison adjustments. | `analysis_quality.json`, `authority_ksi.csv`, `regional_trend_statistics.csv`, `trend_statistics_protocol.json` |
| 8. One-month forecasts | 5,952 candidate cells fixed in 2021-2023; five methods selected in 2024 and tested in 2025. The trailing 12-month mean has test MAE 0.698185 and mean Top-10 overlap 39.17%. Stored evaluations contain 714,240 rows. | `src/forecast.py`, model comparisons, monthly scores, error breakdown and stored predictions |
| 9. Dashboard and CSV | Six Streamlit views, shared recent filters, linked map/ranking/history, conditions, users, statistics, forecasts and exports. Chrome checks on November 26 passed; the standalone engine also passed programmatic checks. Name/code search covers all 353 recent authorities. | `outputs/browser_acceptance.json`, `outputs/place_search_validation.json`, `tests/check_dashboard.py`, `tests/check_offline.cjs` |
| 10. Distributed validation and performance | Full HDFS/Spark processing and Hive equivalence checks: 564 national and 229,519 authority-month groups matched local results. Four layouts, three queries and four executions including warmup produced 48 verified benchmark records. | `outputs/course_cluster/cluster_validation.json`, `outputs/course_cluster/layout_benchmark/` |

## Remaining work

1. Complete team review and reproduce the dashboard on the machines intended for
   the demo. The November 29 standalone export passed headless Chrome checks for
   all six tabs, four chart types, the Westminster filter and a CSV download.
   Teammates still need to review it on their own machines; future exports need
   their own acceptance checks.
2. Obtain teammate GitHub usernames and send collaborator invitations.
3. Resolve the technical limitations documented in
   [PROJECT_QUALITY_REVIEW.md](PROJECT_QUALITY_REVIEW.md) within the agreed scope.
4. Confirm the instructor's final requirements, complete the project and prepare
   the report. Direct Word-to-PDF export previously stalled; the withdrawn draft
   PDF used ReportLab from shared content, not a verified Word export.
5. Review and submit final course deliverables as a team. No final Brightspace
   submission has been made by this workflow.

## Implementation details

The complete pipeline runs source manifests, preparation, summaries, independent
SQL validation, supplementary joins, regional comparisons, statistics, forecast
backtesting and bundle checks in sequence. Candidate releases are activated only
after validation. Repeated activation preserves pointer bytes; invalid hashes
and tampered severity summaries are rejected without changing the active release.

Hotspot annual comparisons require all 24 source months in 2024-2025. Authorities
with fewer observed months are marked incomplete. Daily validation reconciles
nine recent measures, map totals, supplement keys and model outputs.

Authority labels use official names alongside stable codes. Additional references
and 2025 boundary notes are in `metadata/authority_name_updates.json`. An unmatched
place search does not silently change the selected authority.

The proposal allows adjustments for the course environment. The implementation
uses Streamlit, Plotly and Parquet rather than a separate PostgreSQL/PostGIS
service. Full historical processing applies to the collision table; casualty and
vehicle joins use 2024-2025 observations from the five-year supplements. The
course environment is Dataproc/HDFS/Spark/Hive. Hive provides independent
aggregate validation; reported performance timings come from Spark SQL. Local
Pandas/Arrow reproduction is an additional check, not a replacement for cluster
evidence. No AWS or Kubernetes deployment is claimed.

## Interpretation limits

- Counts measure police-reported injury collisions, without traffic volume,
  trips or distance as exposure. They are not individual travel-risk estimates.
- The 2.24% raw rural increase is not a confirmed significant increase after
  month adjustment, overdispersion and multiple-comparison corrections.
- Collision severity shares use collisions with known severity as their
  denominator. Fatal casualties and fatal collisions are different quantities.
- Adjusted severity uses available DfT probabilities and reports coverage.
  Historical authority boundaries and recording methods are not harmonized.
- `present_in_final_release` records observations in a frozen source; it does not
  prove complete authority reporting or rule out future revisions.
- The January 2026 projection uses final data through December 2025. It is an
  occurrence-date projection; backtesting does not reproduce historical release
  delays or establish real-time operational performance.
- Mean Top-10 overlap of 39.17% is not overall prediction accuracy. The predicted
  Top 10 covers approximately 1.01% of national geolocated collisions.
- Zero forecasts can have lower MAE in sparse cells. Results must retain that
  comparison rather than describing every cell as benefiting from the model.
- Benchmark timings depend on query selection, partition layout, file count,
  compression and caches. Neither distributed processing nor Parquet is faster
  under every workload.

## Validation records

| Record | Scope |
|---|---|
| `outputs/bundle_validation.json` | Main aggregates, daily details, supplements and forecast consistency |
| `outputs/dashboard_validation.json` | Streamlit six-view, national and local filter integration |
| `outputs/completion_validation.json` | Full reproduction, comparison, activation idempotence, rollback and regression checks |
| `outputs/operational_status.json` | Real source update, task execution and browser acceptance |
| `outputs/resume_validation_2026-11-26.json` | November 26 validation summary |
| `outputs/pipeline.log` | Complete pipeline execution |
| `tests/test_project.py` | Repeatable boundary and update-failure tests |
| `docs/DATA_DICTIONARY.md` | Units, denominators, missing data, time windows and cell definitions |

Use these records for specific completion claims. Earlier permission failures and
subsequent successful operations are dated in [CHECKPOINT.md](CHECKPOINT.md).
