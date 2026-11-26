"""Compare region-level counts in the same calendar months of 2024 and 2025."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


YEARS = (2024, 2025)
GROUP_KEYS = ["scope", "region"]
PERIOD = ["year", "month"]
COUNTS = ["collision_count", "severity_known", "recorded_ksi", "adjusted_ksi_known", "adjusted_ksi_sum"]
NATIONS = {"E": "England", "S": "Scotland", "W": "Wales"}
URBAN_RURAL = {"1": "Urban", "2": "Rural", "3": "Unallocated"}


def grouped(frame, scope, regions):
    return (frame.assign(scope=scope, region=regions)
            .groupby([*GROUP_KEYS, *PERIOD], as_index=False)[COUNTS].sum())


def compare(monthly, digest):
    counts = monthly.pivot(index=[*GROUP_KEYS, "month"], columns="year", values="collision_count")
    pairs = counts.reindex(columns=YEARS, fill_value=0).fillna(0).astype(int)
    pairs.columns = ["count_2024", "count_2025"]
    pairs = pairs.assign(change=pairs.count_2025 - pairs.count_2024).reset_index()
    pairs["quarter"] = (pairs.month - 1) // 3 + 1
    annual = pairs.groupby(GROUP_KEYS)[["count_2024", "count_2025", "change"]].sum()
    annual["relative_change"] = annual.change.div(annual.count_2024.where(annual.count_2024 > 0))
    annual["months_higher"] = pairs.change.gt(0).groupby([pairs[c] for c in GROUP_KEYS]).sum()
    annual["months_lower"] = pairs.change.lt(0).groupby([pairs[c] for c in GROUP_KEYS]).sum()
    quarters = pairs.groupby([*GROUP_KEYS, "quarter"]).change.sum().unstack(fill_value=0)
    quarters = quarters.reindex(columns=range(1, 5), fill_value=0)
    annual["quarters_higher"] = quarters.gt(0).sum(axis=1)
    annual["quarters_lower"] = quarters.lt(0).sum(axis=1)
    annual["direction"] = np.select(
        [annual[["count_2024", "count_2025"]].min(axis=1).lt(100),
         annual.change.gt(0) & annual.quarters_higher.ge(3),
         annual.change.lt(0) & annual.quarters_lower.ge(3)],
        ["insufficient_counts", "increase_in_at_least_three_quarters", "decrease_in_at_least_three_quarters"],
        default="mixed_or_unchanged")
    annual["observed_months"] = monthly.groupby(GROUP_KEYS).size()
    annual["coverage_status"] = np.where(annual.observed_months.eq(24), "present_in_final_release", "incomplete_authority_period")
    incomplete = annual.observed_months.ne(24)
    annual.loc[incomplete, "direction"] = "incomplete_authority_period"
    for column in ("change", "relative_change", "months_higher", "months_lower", "quarters_higher", "quarters_lower"):
        annual.loc[incomplete, column] = np.nan
    return annual.reset_index().assign(snapshot_sha256=digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", type=Path)
    args = parser.parse_args()
    coverage = pd.read_csv(args.tables / "monthly_coverage.csv")
    digest, = coverage.snapshot_sha256.unique()
    recent = coverage[coverage.year.isin(YEARS)].set_index(PERIOD).sort_index()
    expected = pd.MultiIndex.from_product([YEARS, range(1, 13)], names=PERIOD)
    if not recent.index.equals(expected) or not recent.source_status.eq("present_in_final_release").all():
        raise ValueError("The matched-month comparison requires both complete reporting years")

    authority = pd.read_csv(args.tables / "authority_month.csv", dtype={"authority": "string"})
    authority = authority[authority.year.isin(YEARS)].copy()
    road = pd.read_csv(args.tables / "urban_rural_month.csv", dtype={"urban_or_rural_area": "string"})
    if any(set(frame.snapshot_sha256) != {digest} for frame in (authority, road)):
        raise ValueError("Monthly input uses different snapshots")
    ons = authority.authority.str.fullmatch(r"[ESW]\d{8}", na=False)
    country = authority.authority.where(ons).str[0].map(NATIONS).fillna("Unknown")
    road_type = road.urban_or_rural_area.map(URBAN_RURAL).fillna("Unknown")
    monthly = pd.concat([
        grouped(authority, "national", "Great Britain"),
        grouped(authority, "country", country),
        grouped(authority, "authority", authority.authority),
        grouped(road, "urban_rural", road_type),
    ], ignore_index=True)
    for scope, rows in monthly.groupby("scope"):
        totals = rows.groupby(PERIOD).collision_count.sum()
        if not np.array_equal(totals.to_numpy(), recent.collision_count.to_numpy()):
            raise ValueError(f"Regional totals fail monthly reconciliation for {scope}")
    monthly["recorded_ksi_share"] = monthly.recorded_ksi / monthly.severity_known.where(monthly.severity_known > 0)
    monthly["adjusted_ksi_share"] = monthly.adjusted_ksi_sum / monthly.adjusted_ksi_known.where(monthly.adjusted_ksi_known > 0)
    monthly["snapshot_sha256"] = digest
    monthly.sort_values([*GROUP_KEYS, *PERIOD]).to_csv(args.tables / "regional_month.csv", index=False)
    summary = compare(monthly, digest)
    summary.to_csv(args.tables / "regional_yoy.csv", index=False)
    print(summary[summary.scope.isin(["national", "country", "urban_rural"])].drop(columns="snapshot_sha256")
          .to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
