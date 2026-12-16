# Execution record

Dates refer to America/New_York unless stated otherwise. This record summarizes
completed runs and remaining work. Files under `outputs/` and `data/` are local
artifacts excluded from Git; their paths identify retained evidence, not files
available in a fresh clone.

## November 29, 2026: repository documentation

Repository documentation has been revised in English for team use. The README
provides project scope, installation, validation and contribution instructions.
Data definitions, implementation status, demo instructions and technical findings
remain in their respective documents.

The language check covered all 53 files in the current working version, including
PDF text and metadata, decoded JSON, and the dashboard's compressed data payload.
No Han characters were found. The plotting dependency was rebuilt from Plotly.js
2.35.2 core with the four required trace types and default English locales,
excluding optional calendar extensions. The exported dashboard retains the same
202,452 recent collision records.

Headless Chrome opened all six tabs and rendered scatter, bar, heatmap and
two-dimensional histogram traces without console errors or warnings. The
Westminster January-March 2025 fixture returned 235 collisions and a CSV download
with matching filter metadata. Offline integration and all eight regression
tests passed. Evidence: `outputs/english_repository_verification.json` and
`outputs/english_browser_verification.json`.

The approved proposal's creator metadata was translated from the software's
Chinese product label to `WPS Writer`. Extracted page text is unchanged; all
three pages rendered pixel-identically to the retained original.

Report preparation was deferred at this stage because the project and team
review were ongoing. Commit `64febc3` removed the draft Word/PDF files and build notes from the current
shared branch. Local copies remain in `report/`, which is ignored by Git. Existing
history has not been rewritten. The earlier drafts were not final submissions.

## November 29, 2026: private repository publication

The repository is `https://github.com/SHAOHANYANG/GB_Traffic_Project`. It initially
contained a README and collaboration guide. Visibility was changed to private
before uploading the full project and verified by reading back `PRIVATE`.

All six original local commits through `f8e6743` were preserved. Commit `628de05`
added the standalone dashboard, collaboration guide, audit updates, technical
review and existing scheduled-task changes. Merge `129b455` retained remote
commit `959c55a` and its parent without a force push. Commit `4851a88` documented
publication. All 52 files at that revision matched their remote Git object hashes;
verification is retained in `outputs/github_publication_verification.json`.
The subsequent report withdrawal is recorded above.

The uploaded dashboard passed the offline integration check; all eight Python
regression tests passed. Original authorship remains `SHAOHANYANG`. The report
source lists team NetIDs `sy4782, jz7581, jb9202`. Teammate GitHub usernames are
not yet known, so collaborator invitations have not been sent. Repository
publication is for team review; no final Brightspace submission was made.

The scheduled source update at 09:00 completed successfully with status
`unchanged`. This applies to the configured source manifest, not all possible
DfT releases.

## November 26, 2026: operational validation

- All 108 supplied project files matched the retained local project. The original
  checkpoint archive was preserved.
- Six official source files were downloaded and the complete pipeline ran in
  `data/releases/20261127T000151133253Z/`. The directory timestamp is UTC; the
  local work date was November 26. Validation succeeded before atomic activation.
- The collision SHA-256 remained unchanged, with 9,116,617 valid records. The
  vehicle file hash changed, but a field-by-field comparison keyed by
  `collision_index` and `vehicle_reference` found no added, removed or revised
  records among 937,265 vehicles. Only row order changed. Evidence:
  `outputs/vehicle_revision.json`.
- National and authority monthly tables matched the earlier checkpoint byte for
  byte. The largest model MAE difference was approximately 1.08e-14, attributable
  to floating-point rounding. The selected method and Top-10 results were unchanged.
- Windows task `GB_STATS19_Release_Update` was registered for the normal user
  session with a hidden window and log output. A manually triggered run completed
  with `LastTaskResult=0`. At that time the next run was November 29 at 09:00
  local time. The task requires a signed-in user, an available computer and
  network access. Log: `data/releases/scheduled_update.log`.
- Chrome checks covered all six Streamlit views, OpenStreetMap tiles, combined
  date/authority filters, hotspot cell selection and CSV download. Westminster
  (`E09000033`), January 1 through March 31, 2025, showed 235 collisions. The
  downloaded conditions table also summed to 235, with matching filters and
  source hash. Evidence: `outputs/browser_acceptance.json` and
  `outputs/browser_download_road_conditions.csv`.
- Eight regression tests, candidate-bundle validation, and the standalone HTML's
  embedded-data and filter checks passed. The browser blocked direct file-URL
  access to the standalone HTML in that session; no visual acceptance claim was
  made for that file.
- `outputs/` was synchronized with the validated active release. Cluster evidence
  was retained and the standalone dashboard was regenerated.
- Direct Word-to-PDF export stalled. Draft files were preserved; they were later
  withdrawn from the shared branch. GitHub publication was still pending on
  November 26 and was completed on November 29.

Evidence: `outputs/operational_status.json`,
`outputs/resume_validation_2026-11-26.json` and the browser records above.

## November 25, 2026: pipeline and dashboard integration

The complete `src/pipeline.py` entry point ran from original sources into a new
output directory: 9,116,625 input rows, 9,116,617 valid collisions, 564 national
month groups and 229,519 authority-month groups. Results agreed with the earlier
snapshot.

Weather, lighting, surface conditions, casualty and vehicle views, and CSV exports
were connected to the shared recent filters. Casualties and vehicles were joined
separately, yielding 256,155 and 367,462 records. Severity denominators and Wilson
intervals were added by authority, weekday, hour and road type. Trend analysis
used a year effect, calendar-month fixed effects and a days offset, with
extra-Poisson standard errors and BH/BY corrections.

Source-month gaps block hotspot comparisons; incomplete authority periods have
explicit status labels. Validation covers nine recent daily measures, map totals,
supplement keys and joins, and model outputs. The five-method forecast evaluation
reproduced 714,240 prediction rows. The trailing 12-month mean remained selected
on 2024 validation; 2025 test MAE was 0.698185 and mean Top-10 overlap 39.17%.

Eight regression tests, six-view Streamlit AppTest checks and offline JavaScript
checks passed. The Westminster first-quarter fixture returned 235 collisions,
with consistent conditions and severity denominators. The interactive
`outputs/GB_STATS19_Dashboard.html` replaced the older fixed preview as the
preferred standalone artifact.

Release checks confirmed that reactivating the same version preserves pointer
bytes. An incorrect source hash or tampered daily severity summary was rejected
without changing the active pointer. A six-section draft report was generated
from shared content, with ReportLab rendering instead of direct Word export.

Network/DNS and CIM permissions initially blocked source downloads and task
registration. Those specific blocks were resolved and validated on November 26;
they are historical limitations, not current failures.

Evidence: `outputs/completion_validation.json`, `outputs/bundle_validation.json`,
`outputs/dashboard_validation.json`, `outputs/pipeline.log` and
`outputs/regression_tests.log`.

## November 15, 2026 and subsequent reproduction

| Work | Retained result |
|---|---|
| Approved scope | The October 27 proposal is titled *Great Britain Traffic Collision Analysis and Hotspot Forecasting*. Instructor feedback on November 4 approved the revision. The earlier NYC draft is not the implementation baseline. |
| Frozen sources | The manifest records complete collisions, five-year collision/casualty/vehicle files, the official codebook and severity-adjustment guidance. The full collision CSV has 1,534,937,928 bytes and 9,116,625 records. |
| Preparation | Eight records lacking valid dates were excluded from dated analysis and recorded in `outputs/collision_date_exclusions.csv`. The 9,116,617 valid collisions cover January 1, 1979 through December 31, 2025. Missing coordinates remain in nonspatial totals. |
| Reconciliation | National, authority and road-context totals equal 9,116,617. Independent SQLite queries over full Parquet matched all 564 national months. |
| Recent joins | Of 202,452 collisions in 2024-2025, 202,450 have usable coordinates. All 256,155 casualty and 367,462 vehicle records in scope matched collisions. |
| Forecast baseline | 5,952 candidate cells were fixed using 2021-2023. The trailing 12-month mean was selected in 2024 and tested in 2025. January 2026 remains an unverified projection. |
| HDFS/Spark | The HDFS source hash matched the frozen input. Spark 3.5.3 / YARN application `application_1788279331828_8101` completed full preparation. Fourteen quality fields and all 564 national months matched independent local results. |
| Hive | Hive returned 9,116,617 unique IDs and matched 229,519 authority-month keys across seven measures, including casualty counts, known-count denominators and fatal collisions. Evidence includes `hive_authority.tsv` and `cluster_validation.json`. |
| Benchmarks | Spark benchmark application `application_1788279331828_8103` succeeded. The four-layout experiment, `application_1788279331828_8108`, finished with `SUCCEEDED`: three queries, four layouts and four executions including warmup, totaling 48 records. Each query result was checked for equality. |
| Regional comparisons | National, nation, urban/rural and authority series reconcile for all 24 recent months. Rural counts rose 2.24%; urban counts fell 0.23%. Grid tables retain matched-month increases, decreases and ties. |
| Reproduction | A new local run repeated source verification, preparation, aggregation, SQL checks, analysis and backtesting. Evidence: `outputs/local_reproduction.json`. Stored backtests contain 714,240 rows with observations. |
| Release controls | Controlled tests covered repeated activation, incorrect hashes, and added, revised and missing source IDs. Later real-download and scheduling evidence is recorded in the November 26 section. |

The preparation Spark client remained open after writing complete results. YARN
success and output completion were verified before stopping that project's
waiting client and continuing with Hive. Preparation was not rerun, and unrelated
course tables were not modified. Benchmark evidence was downloaded from completed
outputs and checked against the server SHA-256.

Final report and demo requirements still require confirmation from the course
announcement and team review. Relevant retained course links:
[submission history](https://brightspace.nyu.edu/d2l/lms/dropbox/user/folders_history.d2l?db=1213781&grpid=0&isprv=0&bp=0&ou=625958)
and [instructor feedback](https://brightspace.nyu.edu/d2l/lms/dropbox/user/folder_user_view_feedback.d2l?db=1213781&grpid=0&isprv=0&bp=0&ou=625958).
