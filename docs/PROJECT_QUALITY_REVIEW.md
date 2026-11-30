# Technical review and development priorities

Review date: November 29, 2026 (America/New_York).

This review records findings from the approved Great Britain project, source
code, retained outputs and independent diagnostics. The original models,
evaluation protocol and test results were not changed during the review. Newly
released 2026 provisional record-level outcomes were not downloaded or inspected.

## Assessment

The implementation provides a substantial course prototype: full-source
processing, reconciled results, independent Spark/Hive validation and controlled
storage-layout comparisons. Further work is needed on forecast interpretation,
release timing, failure recovery, portability and team reproduction. These
findings do not establish production readiness, research novelty or a course grade.

The syllabus assigns 30% of the course grade to the project and emphasizes a
data-intensive analytical prototype and demonstration. A more detailed final
rubric was not available for this review. Data volume alone does not establish
research depth: the 1.53 GB collision file can be processed on one machine, and
the forecast operates on a monthly cell panel from 2021 onward rather than on
all historical rows directly. Review should focus on reproducibility, explanation
of methods and whether the evidence supports each conclusion.

## Review scope and evidence

The review covered the proposal, syllabus, forecasting and update code,
validation logic, statistical protocol, tests and execution records. Checks
performed at the time included:

- Revalidation of the active bundle: national and authority summaries, nine
  recent daily measures, map totals, supplement joins and forecast outputs.
- Rerunning all eight regression tests; all passed.
- Independent diagnostics on 71,424 selected-method test cell-months drawn from
  714,240 stored backtest rows, including zeros, errors and subgroup results.
- Separating warmup from measured runs in the 48 layout-benchmark records and
  recalculating medians and variation.
- An offline failure-path probe showing that a missing initialization file can
  leave update status at `checking` without an error record.
- Review of DfT release information, scoring documentation, forecasting guidance,
  reliability guidance and the research references listed below.

The full cluster experiment, multiuser load tests and all browser interactions
were not repeated in this review. Earlier execution evidence and newly performed
checks are distinguished accordingly.

| Area | Finding |
|---|---|
| Data processing | 9,116,617 valid records from a 1,534,937,928-byte source; full processing and quality checks are retained. |
| Distributed methods | Real HDFS/Spark/Hive runs, independent aggregate comparisons and layout experiments provide evidence of implementation. |
| Traceability | Input hashes, independent supplement joins, missing-data definitions and release pointers are present. |
| Statistics | Shares, intervals, association measures, month adjustment and multiple-comparison correction are implemented. Twenty-four recent months do not resolve all temporal dependence or structural change. |
| Forecasting | Chronological validation and simple baselines are appropriate. More complex models do not improve MAE; mechanism, scope and external validation need further work. |
| Usability | Six views, shared filters, CSV exports and name search exist. Earlier cross-device and offline-preview problems require review on teammates' machines. |
| Team reproduction | A successful run on one configured computer does not establish that every member can rebuild, explain or maintain it. |
| Operations | Portable deployment, continuous integration, service targets and comprehensive recovery tests remain incomplete. |
| Research contribution | Standard statistical models, gradient boosting and hotspot visualization alone do not establish novelty. |

The demonstration should explain how missing data, revisions and historical
coding differences are handled in a reproducible analytical workflow. Forecasting
should be presented within its measured limits.

## Forecast results

### Overall comparison

The selected trailing 12-month mean has 2025 test MAE **0.698185**. Independent
diagnostics give an all-zero forecast MAE of **0.804435**. The selected method
therefore reduces overall MAE by approximately **13.2%** relative to zero and
**15.8%** relative to the previous-month baseline. Better zero-forecast performance
in some sparse groups does not imply better zero-forecast performance overall.

| Method | Test MAE | Mean monthly RMSE | Mean Top-10 overlap |
|---|---:|---:|---:|
| Trailing 12-month mean | 0.6982 | 0.9459 | 39.17% |
| Poisson gradient boosting | 0.7160 | 0.9371 | 34.17% |
| Poisson regression | 0.7706 | 1.2327 | 35.83% |
| Same month in previous year | 0.8281 | 1.2810 | 22.50% |
| Previous month | 0.8290 | 1.2819 | 21.67% |

Gradient boosting has slightly lower RMSE but higher MAE and lower Top-10 overlap
than the trailing mean. Explain the objective and error distribution rather than
retuning on the inspected test set to favor a particular model family.

The published RMSE is a mean of monthly RMSE values, approximately 0.945935.
Pooling all test cell-months before taking the square root gives approximately
0.946225. The difference follows from nonlinear averaging.

### Sparsity and geography

The 5,952 candidate cells had at least 12 collisions during 2021-2023.

| Development-period collisions | Candidate-cell share | Selected-method MAE | Zero MAE | Selected-method difference |
|---|---:|---:|---:|---|
| 12-23 | 58.3% | 0.5353 | 0.4226 | Approximately 26.7% higher |
| 24-47 | 26.9% | 0.7548 | 0.8280 | Approximately 8.8% lower |
| 48 or more | 14.8% | 1.2391 | 2.2713 | Approximately 45.4% lower |

Approximately **53.3%** of test cell-months contain no collisions. Absolute-error
loss targets the conditional median, while Poisson deviance targets the
conditional mean. A sparse count distribution can have median zero and positive
mean. Lower zero-forecast MAE alone does not establish better expected-count
estimates or hotspot allocation. Retain MAE and add count and decision scores
aligned with the intended use. [2]

Approximately **96.1%** of candidate cells belong to the England group, defined
by each cell's dominant development-period nation. In Scotland and Wales,
selected-method MAEs are approximately 0.5503 and 0.5096, compared with zero
baseline MAEs of 0.4793 and 0.4060. National averages obscure these differences.

### Coverage and external validity

Candidate cells contain an average **56.6%** of national monthly geolocated
collisions. About 43.4% fall outside the prediction candidates. Mean Top-10
overlap is **39.17%**, with monthly values from **20% to 60%**. Report variation
rather than treating the mean as a stable accuracy rate.

The predicted Top 10 contains approximately **1.01%** of national geolocated
collisions. A small absolute share is not by itself evidence of no value: ten
cells are a small resource budget. Compare against fixed historical hotspots
and other simple rankings under equal area or road-length budgets.

Cold-start geography, cell size and alignment, feature ablation, predictive
distributions, calibration and broader temporal validation remain untested.
The 2025 results have now been inspected repeatedly. Models revised in response
to them cannot continue to treat 2025 as an untouched confirmatory test period.

## Publication timing and source updates

The DfT page reviewed on November 29 had been updated on November 26. Final
validated data extended through 2025, and provisional January-June 2026 data had
also been released. Annual final releases and provisional half-year releases do
not constitute a real-time incident stream. [1]

The updater follows a fixed manifest. `unchanged` means the configured files did
not change; it does not establish that DfT has published no other datasets.
A service intended to follow new releases should discover publication endpoints
and distinguish final, provisional and revised versions.

The January 2026 projection is an occurrence-date exercise based on a later final
snapshot. It does not establish that equivalent information was available in
December 2025. Distinguish retrospective analysis, occurrence-date backtesting,
and operational forecasting using information actually published at the time.

The 2026 provisional release offers an external validation opportunity. Freeze
the new protocol, code and targets before evaluating the original January
projection. Record provisional truth versions and subsequent revisions. Rolling
later months with newly released observations remains retrospective unless the
historical publication timeline is reconstructed explicitly.

## Reliability and reproducibility

The current design has source manifests, independent hashes, partitioned Parquet,
equivalent SQL checks, separate supplement joins, isolated builds, pre-activation
validation, an atomic pointer, a concurrency lock and retention of the previous
release after tested failures. Actual downloads and scheduled runs are recorded.
These controls do not cover every failure path.

| Gap | Observed evidence | Required improvement and acceptance criterion |
|---|---|---|
| Initialization error reporting | A missing active quality file raises an exception before the main `try` block, leaving status at `checking` without `error`. | Record stage and cause for missing files, malformed JSON and access failures; preserve the active version. |
| Lock recovery | Exclusive creation, PID and `finally` cleanup exist, but forced termination can leave a lock. | Record owner/time, diagnose stale locks and provide audited recovery without deleting a live writer's lock. |
| Download cost and retention | Every full update downloads all configured files and retains candidate directories. No explicit retention ceiling or staged resume was found. | Separate discovery, integrity checks and rebuilding; define capacity, retention and resumable stages. |
| Release identity | All inputs have hashes, but the prominent snapshot ID is primarily the collision hash. | Bind all inputs, code commit, dependencies, configuration and evaluation protocol in a delivery manifest. |
| Research and service configuration | Report/test years and codebook references are tied to the current study window. | Preserve the frozen study while separately configuring current reporting windows and publication discovery. |
| Required artifacts | Validation can skip detail and supplement checks when `dashboard_collisions.parquet` is absent. | Require version-specific artifacts; make compatibility with older bundles explicit. |
| Portability | Windows fonts, a local D-drive Python path and Windows scheduling remain environment dependencies; no container, environment lock or CI workflow was found. | Rebuild on another machine from documented sources; automate essential checks and verify rollback. |
| Service measurements | Single-machine and historical browser checks exist; multiuser latency, memory, availability and alerts have not been measured. | Define freshness and service targets, then measure p95 latency, resources, update success, notification and recovery time. |

The active bundle passed consistency checks and all eight existing regression
tests. These gaps do not mean every listed failure has occurred; the initialization
probe exposes a case outside the current tests.

Reliability targets should follow user needs. Define users, acceptable data age,
response time and failure detection before selecting additional infrastructure.
[4] A practical next step is a reproducible analysis service with versioned inputs
and recoverable updates. Continue using Parquet and lightweight queries where
sufficient; assess PostGIS if road or administrative polygon queries require it.

## Storage-layout experiment

Each query/layout combination has three measured executions after warmup.
Operating-system caches were not controlled. File count, compression and format
also vary together, limiting causal interpretation.

- Full-history monthly aggregation: unpartitioned Parquet median approximately
  **0.558 seconds**, monthly-partitioned Parquet approximately **1.885 seconds**.
  Monthly partitioning was approximately **3.38 times slower** for that query.
- Recent-hotspot query: approximately **0.312 versus 0.303 seconds**. The 0.009-second
  difference is within overlapping measurement ranges and does not establish a
  reliable improvement.
- Partitioning provided a larger improvement for the recent CSV query.

A useful extension asks when partition pruning is outweighed by small-file and
scheduling overhead. Vary selectivity, date windows and partition granularity;
randomize run order; increase repetitions; record plans, bytes scanned, write
cost, peak memory and total workflow time. The objective is to establish useful
conditions for partitioning, not universal speed claims.

## Potential research directions

### A. Sparsity, spatial scale and model benefit

Determine when more complex models outperform historical methods under different
frequencies, spatial scales and prediction objectives.

1. Retain the five-method baseline and original 2025 results unchanged.
2. Add zero and fixed historical-hotspot baselines. Consider Poisson, negative
   binomial or hierarchical models; zeros alone do not justify zero inflation.
3. Compare projected 500 m, 1 km and 2 km cells and half-cell shifts. Hold area,
   road length or another resource budget constant rather than comparing the
   same Top 10 across unequal cell areas.
4. Report MAE, count scores, hotspot coverage and calibration by sparsity and nation.
5. Use outer temporal splits. Candidate selection, tuning, thresholds and feature
   handling must not use future outcomes in each fold. Reserve a new period or
   geography for any confirmatory claim.

The contribution could be a reproducible statement of model applicability rather
than a new architecture. Existing STZINB-GNN work already addresses road-level
sparsity and uncertainty; adding a negative-binomial model or GNN name alone is
not novel. [5]

### B. Publication-delay and revision-aware evaluation

Compare final-snapshot backtests with evaluation based on information available
at the time. Record occurrence date, first-publication date, download time,
provisional/final status and revisions. Use retrievable versions and state where
historical snapshots are unavailable rather than reconstructing them without
evidence. Attribute differences to record revisions, missing fields, boundaries
or severity adjustments. Check version availability before committing to this
research direction.

### C. Hotspot decisions under a fixed resource budget

Compare forecasts with simple historical rankings under equal road-length or
area budgets, measuring covered collisions and severe outcomes. Keep geography,
severity coding and exposure definitions consistent. Without traffic volume or
distance, conclusions concern count concentration rather than individual risk.

Prior research connects sparse prediction with resource allocation and response
simulation. [6] An offline budget evaluation can test decision value without
claiming actual reductions in collisions or emergency response time.

## Priorities and acceptance criteria

| Priority | Deliverable | Acceptance criterion |
|---|---|---|
| P0 | Confirm submission rules, attribution and team responsibilities | The team understands the authorized scope and can explain its work and key design decisions. |
| P0 | Freeze the current baseline | Inputs, code, parameters, metrics and original tests can be reproduced; new experiments do not silently replace them. |
| P1 | Strengthen forecast interpretation | Zero/historical baselines, sparsity/nation breakdowns and count/decision scores explain where methods improve or deteriorate. |
| P1 | External validation | Freeze the protocol before testing January 2026; version provisional outcomes and document publication delay. |
| P1 | Portability and recovery | Verify a new-machine build, initialization failures, truncated downloads, forced termination, corrupt inputs and rollback. Failures must preserve usable previous outputs and record recovery. |
| P2 | Expand layout experiments | Establish selectivity and partition-granularity conditions with resource measurements and repeated runs. |
| P2 | Select one research direction | State a hypothesis, controls, validation, limitations and reproducible results in relation to prior work. |

Complete the course deliverable and team reproduction first. Direction A is the
closest extension to the present results; provisional 2026 data can support
additional validation. Versioning and evaluation infrastructure can serve both
reliability work and research without starting every extension at once.

## References and retained evidence

Internal evidence includes the approved proposal; syllabus pages 2-3 and 6;
`src/forecast.py`, `src/update_release.py`, `src/validate_bundle.py` and
`src/trend_statistics.py`; the data-quality, completion and operational JSON
records; model comparisons, monthly scores, error breakdown and stored
predictions; and cluster validation and layout runs.

Independent diagnostics are retained outside the source repository in workspace
`tmp/gb_project_review_20261129/diagnostics.json`. They did not replace the
original model results.

1. DfT. [Road safety open data](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data).
   Source scope, publication timing and provisional/final releases.
2. scikit-learn 1.6. [Metrics and scoring](https://scikit-learn.org/1.6/modules/model_evaluation.html).
   Scoring functions and prediction targets.
3. Hyndman and Athanasopoulos. [Forecasting: Principles and Practice, Chapter 5](https://otexts.com/fpp3/toolbox.html).
   Baselines, evaluation and prediction intervals.
4. Google SRE. [Implementing SLOs](https://sre.google/workbook/implementing-slos/).
   Service objectives and reliability priorities.
5. Gao et al. (2023). [Uncertainty Quantification in Road-level Traffic Risk Prediction by STZINB-GNN](https://arxiv.org/abs/2307.13816).
   Its task and case study differ from this project; reported performance does not transfer directly.
6. Vazirizade et al. (2021). [Learning Incident Prediction Models Over Large Geographical Areas for Emergency Response Systems](https://arxiv.org/abs/2106.08307).
   Joint evaluation of sparse predictions and resource allocation.
