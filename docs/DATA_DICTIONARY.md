# Data dictionary

## Source records and versions

The primary observation is a police-reported injury road collision. The source
identifier is `collision_index`. Raw CSV files are retained unchanged;
`metadata/source_manifest.json` records filenames, sources, sizes, row counts and
SHA-256 hashes.

`snapshot_sha256` identifies the complete collision CSV. Supplements and the
codebook have separate hashes in the manifest. Analytical tables must use the
same manifest input set; an unchanged collision hash does not establish that
supplementary files are unchanged.

| Field | Definition and handling |
|---|---|
| `collision_id` | Trimmed `collision_index`. Missing IDs and invalid dates are excluded from dated analysis. The first valid source record is retained for each ID. |
| `collision_date` | Source `date`, parsed as `%d/%m/%Y` and checked against the source year. Invalid dates remain in quality counts and exclusion records. |
| `year`, `month` | Derived from collision occurrence date, not download or publication date. |
| `weekday` | Derived from the date; Monday = 1, Sunday = 7. |
| `hour` | Source time must match `HH:MM`, with hours 00-23 and minutes 00-59. Otherwise missing. |
| `authority` | Prefer an ONS code matching `[ESW]` and eight digits; otherwise retain `legacy:<district>`, or `UNKNOWN` if unresolved. Historical boundaries are not harmonized. |
| `latitude`, `longitude` | Numeric source coordinates; no location imputation. |
| `valid_geo` | Latitude 49-61.5 and longitude -9 to 3. This is a plausibility filter, not a country-polygon intersection. |
| `severity` | 1 = Fatal, 2 = Serious, 3 = Slight; other values are missing. This is the collision's most severe outcome, not each casualty's outcome. |
| `ksi` | 1 for fatal or serious collisions, 0 for slight collisions, missing for unknown severity. |
| `adjusted_ksi` | 1 for fatal collisions. From 2005 onward, nonfatal collisions use the DfT serious-injury probability when it lies in [0, 1]. No imputation across records. |
| `number_of_casualties`, `number_of_vehicles` | Nonnegative integers; other values are missing. People and vehicles are different units from collisions. |
| `*_label` | Category labels from the official workbook's `2024_code_list`. Missing, invalid and unmapped categories remain explicit. |

## Aggregates and denominators

| Measure | Unit, denominator and exclusions |
|---|---|
| `collision_count` | Deduplicated collisions with valid dates. Missing coordinates are retained outside map analysis. |
| `fatal_count` | Collisions with `severity == 1`; not the number of people killed. |
| `severity_known` | Collisions with severity 1, 2 or 3. |
| `recorded_ksi` | Serious or fatal collisions. |
| `recorded_ksi_share` / `ksi_share` | `recorded_ksi / severity_known`; missing when the denominator is zero. |
| `ci_low`, `ci_high` in share tables | Wilson 95% intervals for the recorded share. These do not automatically account for spatial dependence or multiple comparisons. |
| `adjusted_ksi_known` | Collisions with an available adjusted value; historical summaries start in 2005. |
| `adjusted_ksi_sum` | Sum of available adjusted severity probabilities; may be fractional. |
| `adjusted_ksi_share` | Probability sum divided by the number of available adjusted values. Report the coverage denominator. |
| `casualty_count_known` | Collisions with a usable casualty count. |
| `casualties` | Sum of available casualty counts. Missing counts contribute zero to the sum only; the number of missing records must also be reported. |
| `valid_geo` in aggregates | Collisions with usable coordinates. `collision_count - valid_geo` is the map exclusion count. |

## Casualty and vehicle supplements

Casualties and vehicles are joined separately to unique collisions through
many-to-one joins. Date, authority and collision severity come from the matched
collision. Joining the two supplements to each other would multiply records.

| Table or field | Definition |
|---|---|
| `dashboard_casualty.parquet` | Matched 2024-2025 casualties; unique key: collision ID, vehicle reference, casualty reference. |
| `dashboard_vehicle.parquet` | Matched 2024-2025 vehicles; unique key: collision ID and vehicle reference. |
| `records` | Number of people or vehicles in a category, depending on the table. |
| `distinct_collisions` | Distinct collisions involving the category; categories may overlap. |
| `fatal_casualties` | People with `casualty_severity == 1`. |
| Vehicle-category severity share | Deduplicate collision IDs within each vehicle category; use collisions with known severity as the denominator. |

## Temporal coverage and hotspots

`monthly_coverage.csv` enumerates the historical calendar months.
`present_in_final_release` means the frozen source contains observations for that
month; `missing` means no observations are present; `partial_last_month` means
the cutoff is before month-end. Missing data and zero collisions are different.
This field alone cannot establish complete reporting by every police authority.

Hotspot year comparisons require all 24 source months in 2024-2025. Authorities
with fewer than 24 observed months receive
`coverage_status = incomplete_authority_period`; no definite directional inference
is produced. Absent authority-months cannot simply be interpreted as zero.

| Field | Definition |
|---|---|
| `grid_lat`, `grid_lon` | `floor(latitude / 0.01)` and `floor(longitude / 0.015)`, including downward rounding for negative longitude. |
| Cell center | `((grid_lat + 0.5) * 0.01, (grid_lon + 0.5) * 0.015)`. Physical width varies with latitude. |
| `rank` | Descending collision count in the selected scope; ties use ascending latitude and longitude cell indices. |
| `persistent_top10_both_years` | Top 10 in both 2024 and 2025 within the same scope, with complete authority observation months. |
| Hotspot `direction` | With at least 10 collisions in each year, changes >= 20% are `increasing`, <= -20% are `decreasing`, otherwise `stable`. Insufficient counts or coverage receive separate statuses. |
| `months_higher/lower/unchanged` | Matched calendar-month comparisons for the same cell. Interpret only when source and authority coverage requirements are met. |

Authority-level descriptive comparisons align the same months in 2024 and 2025.
Each year needs at least 100 collisions. A directional label requires the annual
change and at least three matched quarters to agree. Nation is inferred from the
reported ONS authority-code prefix; unresolved records remain `Unknown`.

## Trend statistics and forecasts

The trend `rate_ratio` is the 2025/2024 ratio of daily reported collision counts,
controlling for calendar month. It is not a travel-risk ratio. Trend-table
`ci_low/high` are log-scale Wald intervals for the year effect, rather than Wilson
share intervals. Standard errors are enlarged when `pearson_dispersion > 1`.
`q_value` and `q_value_by` apply BH and BY corrections within scope. Estimates are
not produced for fewer than 24 observed months or fewer than 100 collisions in
either year.

Forecast candidates are cells with at least 12 collisions during 2021-2023.
Methods are selected in 2024 and tested in 2025. `lag1`, `lag12`, `last3`, `last12`
and `casualties_last3` are shifted before calculation. `sin_month/cos_month` use
only the target month's calendar information.

| Measure | Definition |
|---|---|
| `mae`, `rmse` | Monthly candidate-cell count errors, in collisions per cell-month. Summary tables average monthly scores. |
| `top10_overlap` | Fraction of predicted Top-10 cells present in the actual national Top 10. The actual ranking may include cells outside the candidate set. |
| `top10_gb_geo_coverage` | Actual collisions in the predicted Top 10 divided by national geolocated collisions that month. |
| `candidate_gb_geo_coverage` | Actual collisions in candidate cells divided by national geolocated collisions that month. |
| `forecast_data_cutoff` | Last occurrence date permitted for the prediction. |
| `target_month`, `horizon_months` | Target calendar month and forecast horizon; the implemented horizon is one month. |
| `phase` | `validation`, `test` or `projection`. Projections have no observed outcomes. |

Historical and forecast views state their own observation windows. Recent date
and authority filters do not retrain the fixed backtest. Exports retain the
snapshot identifier; recent exports also retain the selected scope.
