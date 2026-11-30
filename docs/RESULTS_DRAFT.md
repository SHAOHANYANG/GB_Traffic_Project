# Great Britain Traffic Collision Analysis and Hotspot Forecasting

Working analytical results for team review. Report preparation is deferred until the project and team review are complete. See `docs/PROPOSAL_AUDIT.md` for implementation status and `outputs/completion_validation.json` for retained local validation evidence.

The added quasi-Poisson uncertainty analysis controls calendar month and days of observation. The estimated national 2025/2024 daily count ratio is approximately 1.0085 (95% interval 0.9836–1.0340); the rural ratio is 1.0249 (0.9974–1.0531). Neither interval excludes one. Descriptive year-over-year change labels should not be presented as statistically established increases. BH and BY adjusted values are retained in `tables/regional_trend_statistics.csv`.

Working results for CS-GY 6513, Fall 2026. Source: Department for Transport STATS19 final release through 2025. The primary recent reporting window is January 2024 through December 2025.

## Data and validation

The complete collision CSV contained **9,116,625 records** and occupied **1,534,937,928 bytes**. Eight records had a missing occurrence date and are documented separately. The prepared dataset contains **9,116,617 unique collisions** spanning 564 observed calendar months. The SHA-256 of the raw file is `7b80a3a8d9df7b54633a4019e73c8512ca052b166ca2afac0fff4d1448565edc`. The original CSV remains intact.

The pipeline reconciled national, local-authority and road context totals to the prepared row count. On the NYU Dataproc cluster, the HDFS copy matched the frozen SHA-256, and Spark 3.5.3 on YARN prepared and partitioned the full file. Hive returned 9,116,617 unique identifiers. Collision counts, severity denominators, serious or fatal counts and usable coordinate counts matched the independent local results in all 564 months.

Hive also matched all 229,519 authority-month groups across seven measures including casualty totals, known casualty counts and fatal collisions. The downloaded TSV matched the independent local file byte for byte after normalizing it to the same column order and TSV format.

![Annual collision counts](../outputs/figures/gb_annual_collisions.png)

Historical comparison requires attention to geography and recording practices. In the complete file, 4,887,437 prepared collisions did not have coordinates usable by the grid rule. Only two recent records were excluded from maps on this basis. Old numeric local-authority codes remain separate from later ONS codes. DfT severity adjustment estimates are tracked from 2005 onward and their denominators are reported separately. Counts describe police-reported injury collisions on public roads.

## Recent collisions and road users

| Measure | 2024 | 2025 |
|---|---:|---:|
| Reported injury collisions | 100,927 | 101,525 |
| Reported fatal collisions | 1,502 | 1,453 |
| Reported serious or fatal collisions | 25,069 | 26,644 |
| Recorded casualties | 128,272 | 127,883 |
| Pedestrian casualties in linked records | 19,176 | 19,978 |
| Cyclist casualties in linked records | 14,549 | 16,042 |

The 2024–2025 joins matched all 256,155 casualty records and all 367,462 vehicle records in the analysis scope. Each supplement was linked separately to unique collisions. Vehicle category collision counts can overlap because a collision can involve several vehicle types.

The recorded severity comparison included 339 ONS local authorities with at least 100 known outcomes and 201,575 collisions. The chi-square statistic was 6,034.84 with 338 degrees of freedom and Cramér’s V of 0.173. The p-value fell below floating-point resolution. The analysis is descriptive of these police records. Recording differences and spatial dependence limit inference from the nominal test.

## Matched calendar months by region

Each month of 2025 was compared with the same month of 2024. Rural counts rose from 33,620 to 34,373 (+2.24%), with an increase in all four quarter pairs. Urban counts fell from 67,304 to 67,148 (−0.23%), with a decrease in two of four quarter pairs. England increased by 0.61%, Wales by 3.12%, and Scotland decreased by 1.51%. Records with no resolvable nation or urban/rural allocation are retained in the corresponding reconciliation. These are counts of reported collisions, without a travel-exposure denominator. Comparing the same calendar months accounts for common seasonal timing, with two years of observations and possible changes in local reporting and boundaries.

For authority-level summaries, both years must contain at least 100 collisions before assigning a direction. An increase or decrease requires the annual count and at least three of the four matched quarters to move in that direction. The threshold is descriptive. The dashboard presents the underlying monthly values and exports the summary. The hotspot table also reports how many matching calendar months increased, decreased, or stayed equal for each cell.

## Hotspots and forecast

We placed usable coordinates in fixed 0.01° latitude by 0.015° longitude cells. The leading Great Britain cell recorded 303 collisions across the reporting window. The dashboard recomputes the same Top 10 criteria on the selected dates and local authority. It can drill into each selected cell’s monthly trend and export the ranked table.

The forecast compares expanding one-month-ahead predictions across 5,952 cells with at least 12 observed collisions during the 2021–2023 development period. The 2024 validation MAE selected the trailing 12-month average before the 2025 rolling test. The outcome is the collision count at the grid and month level.

| Method | 2025 test MAE | 2025 test RMSE | Actual Top 10 overlap |
|---|---:|---:|---:|
| Previous month | 0.829 | 1.282 | 21.7% |
| Same month last year | 0.828 | 1.281 | 22.5% |
| Trailing 12-month mean | **0.698** | 0.946 | **39.2%** |
| Poisson regression | 0.771 | 1.233 | 35.8% |
| Poisson gradient boosting | 0.716 | **0.937** | 34.2% |

Test candidates covered about 56.6% of geocoded collisions per month on average. The trailing average’s predicted Top 10 accounted for about 1.01% of all geocoded collisions per month. The results indicate reasonable persistence of some top locations, combined with limited coverage from 10 cells at a national scale. Forecast comparisons replay occurrence dates from a single finalized release. The replay does not reproduce DfT publication delays or historical snapshots. The January 2026 projection is one month after the December 2025 data cutoff and awaits validation with final outcomes.

The backtest archive contains 714,240 cell-month predictions across five methods and 24 months. The zero forecast is a diagnostic on the same candidate panel. With 12–23 development-period collisions, its 2025 MAE was 0.423, compared with 0.535 for the trailing mean. At 48 or more development-period collisions, MAE was 2.271 for the zero forecast and 1.239 for the trailing mean. The national trailing-mean score masks this frequency effect. Errors are also broken down by the nation accounting for the most collisions in each grid cell during 2021–2023. The 2024 model selection remains the basis of the projection.

## Distributed performance

The same 9,116,617 prepared records and fields occupied 1,538,927,076 logical bytes as unpartitioned CSV and 206,360,033 as month-partitioned Parquet, a reduction of 86.6%. Converting the prepared Parquet dataset to CSV took 24.14 seconds and was timed separately.

| Spark query | CSV median | Parquet median | Ratio |
|---|---:|---:|---:|
| National monthly counts | 9.75 s | 2.10 s | 4.6× |
| Recent local authority counts | 9.31 s | 0.41 s | 22.8× |
| Recent Top 10 grids | 9.19 s | 0.39 s | 23.5× |

Each median uses three measured repetitions following one warm-up. Spark materialized and compared each query result. Both layouts were read from the same HDFS cluster using the same Spark application. Parquet was partitioned by year and month and CSV was unpartitioned. The comparison combines file format and layout. Operating system cache state was uncontrolled.

A further YARN application (`application_1788279331828_8108`) wrote all four format and layout combinations from the same 12-way input shuffle. The CSV variants were uncompressed. Parquet used Snappy. The rows below report logical size in decimal MB and median wall-clock seconds over three runs after a warm-up. Each materialized query returned identical values across the four variants.

| Layout | MB | Files including success marker | Write (s) | National months (s) | Recent authorities (s) | Recent hotspots (s) |
|---|---:|---:|---:|---:|---:|---:|
| CSV, unpartitioned | 1,538.9 | 13 | 26.44 | 9.007 | 10.102 | 8.564 |
| CSV, year/month | 1,472.8 | 565 | 33.57 | 10.531 | 0.586 | 0.602 |
| Parquet, unpartitioned | 201.5 | 13 | 22.77 | 0.558 | 0.383 | 0.312 |
| Parquet, year/month | 206.4 | 565 | 50.25 | 1.885 | 0.330 | 0.303 |

Partitioning sharply reduced both recent CSV query times. The full-period Parquet query was slower with partitioning, where the plan still had to read all monthly partitions. Unpartitioned Parquet also had the smallest footprint and lowest write time in this run. These are measurements of the observed Spark plans and HDFS files. Format includes the stated compression choices, partitioning changes the number of files, and operating system caches were uncontrolled.

**Source:** [Department for Transport Road safety open data](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data).
