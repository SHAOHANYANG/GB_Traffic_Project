"""Decode published codes, analyze road users, and rank and compare recent hotspots."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.dataset as ds
from openpyxl import load_workbook
from scipy.stats import chi2_contingency


GRID = ["grid_lat", "grid_lon"]
START = "2024-01-01"
END = "2025-12-31"


def require_reporting_coverage(tables):
    coverage = pd.read_csv(tables / "monthly_coverage.csv")
    recent = coverage[coverage.year.isin([2024, 2025])]
    expected = {(year, month) for year in (2024, 2025) for month in range(1, 13)}
    if (set(zip(recent.year, recent.month)) != expected or len(recent) != 24
            or not recent.source_status.eq("present_in_final_release").all()):
        raise ValueError("Hotspot changes require all 24 reporting months; source gaps cannot be filled with zero")


def codebook(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        lookup = {}
        for table, field, code, label, _ in list(workbook["2024_code_list"].values)[1:]:
            if table and field and code is not None and label:
                lookup[table, field, str(code)] = label
        return lookup
    finally:
        workbook.close()


def labels(values, lookup, table, field):
    return values.map(lambda code: lookup.get((table, field, str(code)), f"Unmapped ({code})"))


def supplements(raw, collision_data, lookup, out, digest):
    recent = ds.dataset(collision_data, format="parquet", partitioning="hive").to_table(
        columns=["collision_id", "collision_date", "year", "authority", "ksi", "snapshot_sha256"],
        filter=ds.field("year").isin([2024, 2025])).to_pandas()
    if not recent.snapshot_sha256.eq(digest).all() or recent.collision_id.duplicated().any():
        raise ValueError("Recent collision table must contain unique IDs and a single verified snapshot")
    results = {}
    for table, columns, keys in (
        ("casualty", ["casualty_reference", "vehicle_reference", "casualty_type", "casualty_severity"],
         ["vehicle_reference", "casualty_reference"]),
        ("vehicle", ["vehicle_reference", "vehicle_type"], ["vehicle_reference"]),
    ):
        recent_rows = pd.read_csv(raw / f"dft-road-casualty-statistics-{table}-last-5-years.csv",
                                  dtype="string", usecols=["collision_index", "collision_year", *columns])
        recent_rows = recent_rows[recent_rows.collision_year.isin(["2024", "2025"])].rename(
            columns={"collision_index": "collision_id"})
        input_rows = len(recent_rows)
        invalid = recent_rows[["collision_id", *keys]].isna().any(axis=1)
        clean = recent_rows.loc[~invalid].drop_duplicates(["collision_id", *keys])
        joined = clean.merge(recent, on="collision_id", how="left", validate="many_to_one", indicator=True)
        unlinked = int(joined._merge.ne("both").sum())
        matched = joined[joined._merge.eq("both") & joined.collision_year.eq(joined.year.astype("Int32").astype("string"))].copy()
        category = f"{table}_type"
        matched[category] = matched[category].fillna("missing")
        matched["category_label"] = labels(matched[category], lookup, table, category)
        measures = matched.groupby(["year", category, "category_label"], dropna=False).agg(
            records=("collision_id", "size"), distinct_collisions=("collision_id", "nunique")).reset_index()
        measures["snapshot_sha256"] = digest
        measures.to_csv(out / f"{table}_categories.csv", index=False)
        detail_columns = ["collision_id", "collision_date", "authority", "category_label", "ksi", "snapshot_sha256"]
        if table == "casualty":
            detail_columns.extend(["casualty_reference", "vehicle_reference", "casualty_severity"])
        else:
            detail_columns.append("vehicle_reference")
        matched[detail_columns].to_parquet(out / f"dashboard_{table}.parquet", index=False)
        if table == "casualty":
            people = matched[matched[category].isin(["0", "1"])].copy()
            people["casualty_severity"] = people.casualty_severity.fillna("missing")
            by_severity = people.groupby(["year", "authority", "category_label", "casualty_severity"]).size()
            by_severity.rename("casualty_records").reset_index().assign(snapshot_sha256=digest).to_csv(
                out / "pedestrian_cyclist_casualties.csv", index=False)
        results[table] = dict(input_recent=input_rows, invalid_keys=int(invalid.sum()),
                              duplicate_keys=int((~invalid).sum()) - len(clean), unlinked=unlinked,
                              year_mismatch=len(joined) - unlinked - len(matched), matched=len(matched))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet")
    parser.add_argument("raw", type=Path)
    parser.add_argument("tables", type=Path)
    parser.add_argument("figures", type=Path)
    args = parser.parse_args()
    args.tables.mkdir(parents=True, exist_ok=True)
    require_reporting_coverage(args.tables)
    lookup = codebook(next(args.raw.glob("*data-guide-2025.xlsx")))
    detail = ds.dataset(args.parquet, format="parquet", partitioning="hive").to_table(
        filter=ds.field("year").isin([2024, 2025])).to_pandas()
    for column in ("road_type", "urban_or_rural_area", "weather_conditions", "light_conditions", "road_surface_conditions"):
        detail[f"{column}_label"] = labels(detail[column].astype("string").fillna("missing"), lookup, "collision", column)
    detail.to_parquet(args.tables / "dashboard_collisions.parquet", index=False)
    dictionary = [dict(table=table, field=field, code=code, label=label)
                  for (table, field, code), label in lookup.items()]
    pd.DataFrame(dictionary).to_csv(args.tables / "official_codebook.csv", index=False)
    grid = pd.read_csv(args.tables / "grid_day.csv", parse_dates=["collision_date"])
    national = pd.read_csv(args.tables / "national_month.csv")
    authority = pd.read_csv(args.tables / "authority_day.csv")
    digest, = national.snapshot_sha256.unique()
    for table in (grid, authority):
        if not table.snapshot_sha256.eq(digest).all():
            raise ValueError("Analysis input mixes snapshot versions")
    index = [*GRID, "scope"]
    counts = pd.concat([grid.assign(scope="Great Britain"), grid.rename(columns={"authority": "scope"})])
    ranks = counts.groupby(index).collision_count.sum().reset_index().sort_values(
        ["scope", "collision_count", *GRID], ascending=[True, False, True, True])
    ranks["rank"] = ranks.groupby("scope").cumcount() + 1
    ranks[ranks["rank"].le(10)].assign(snapshot_sha256=digest).to_csv(args.tables / "hotspot_top10.csv", index=False)

    monthly_grid = (counts.assign(year=counts.collision_date.dt.year, month=counts.collision_date.dt.month)
                    .groupby([*index, "year", "month"], as_index=False).collision_count.sum())
    annual_grid = monthly_grid.groupby([*index, "year"], as_index=False).collision_count.sum()
    annual_grid = annual_grid.sort_values(["scope", "year", "collision_count", *GRID], ascending=[True, True, False, True, True])
    annual_grid["annual_rank"] = annual_grid.groupby(["scope", "year"]).cumcount() + 1
    top_years = annual_grid[annual_grid.annual_rank.le(10)].groupby(index).year.nunique()
    paired = annual_grid.set_index([*index, "year"]).collision_count
    change = paired.unstack("year", fill_value=0).reindex(columns=[2024, 2025], fill_value=0)
    change.columns = ["count_2024", "count_2025"]
    change["difference"] = change.count_2025 - change.count_2024
    change["relative_change"] = change.difference.div(change.count_2024.where(change.count_2024.gt(0)))
    change["direction"] = np.select(
        [change[["count_2024", "count_2025"]].min(axis=1).lt(10),
         change.relative_change.ge(.2), change.relative_change.le(-.2)],
        ["insufficient_counts", "increasing", "decreasing"], default="stable")
    change["persistent_top10_both_years"] = top_years.reindex(change.index).fillna(0).eq(2)
    matched = (monthly_grid.pivot(index=[*index, "month"], columns="year", values="collision_count")
               .reindex(columns=[2024, 2025], fill_value=0).fillna(0))
    monthly_change = matched[2025] - matched[2024]
    change["months_higher"] = monthly_change.gt(0).groupby(level=index).sum().astype(int)
    change["months_lower"] = monthly_change.lt(0).groupby(level=index).sum().astype(int)
    change["months_unchanged"] = 12 - change.months_higher - change.months_lower
    authority_periods = (pd.read_csv(args.tables / "authority_month.csv", dtype={"authority": "string"})
                         .query("2024 <= year <= 2025").groupby("authority").size())
    observed_months = change.index.get_level_values("scope").map(authority_periods).to_numpy()
    observed_months = np.where(change.index.get_level_values("scope") == "Great Britain", 24, observed_months)
    change["observed_authority_months"] = observed_months
    change["coverage_status"] = np.where(observed_months == 24, "present_in_final_release", "incomplete_authority_period")
    incomplete = change.coverage_status.ne("present_in_final_release")
    change.loc[incomplete, "direction"] = "incomplete_authority_period"
    change.loc[incomplete, "persistent_top10_both_years"] = False
    for column in ("relative_change", "months_higher", "months_lower", "months_unchanged"):
        change.loc[incomplete, column] = np.nan
    change.assign(snapshot_sha256=digest).reset_index().to_csv(args.tables / "hotspot_changes.csv", index=False)

    authority = authority.groupby("authority")[["severity_known", "recorded_ksi", "collision_count"]].sum()
    authority = authority[authority.severity_known.gt(0)].copy()
    n, k, z = authority.severity_known, authority.recorded_ksi, 1.95996398454
    p = k / n
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    margin = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    authority = authority.assign(ksi_share=p, ci_low=(center - margin).clip(0, 1),
                                 ci_high=(center + margin).clip(0, 1), snapshot_sha256=digest)
    authority.to_csv(args.tables / "authority_ksi.csv")
    eligible = authority[authority.index.str.fullmatch(r"[ESW]\d{8}") & authority.severity_known.ge(100)]
    observed = np.array([eligible.recorded_ksi, eligible.severity_known - eligible.recorded_ksi]).T
    chi2, p_value, dof, expected = chi2_contingency(observed)
    stats = dict(scope=f"{START} through {END}; reported severity; ONS authority codes with >=100 known outcomes",
                 chi_square=float(chi2), p_value=float(p_value) if p_value > 0 else None,
                 p_value_display=f"{p_value:.3g}" if p_value > 0 else "Below floating-point range",
                 degrees_of_freedom=int(dof),
                 min_expected=float(expected.min()), authorities=len(eligible), total=int(observed.sum()),
                 cramers_v=float(np.sqrt(chi2 / observed.sum())), snapshot_sha256=digest)
    conditions = pd.read_csv(args.tables / "conditions.csv", dtype={"code": "string"})
    conditions["label"] = [lookup.get(("collision", col, code), f"Unmapped ({code})")
                           for col, code in zip(conditions.condition, conditions.code)]
    conditions.to_csv(args.tables / "conditions_decoded.csv", index=False)
    road_context = pd.read_csv(args.tables / "road_context_year.csv",
                               dtype={"road_type": "string", "urban_or_rural_area": "string"})
    for column in ("road_type", "urban_or_rural_area"):
        road_context[f"{column}_label"] = labels(road_context[column].fillna("missing"), lookup, "collision", column)
    road_context.to_csv(args.tables / "road_context_year_decoded.csv", index=False)
    stats["join_quality"] = supplements(args.raw, args.parquet, lookup, args.tables, digest)
    (args.tables / "analysis_quality.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")

    args.figures.mkdir(parents=True, exist_ok=True)
    annual = national.groupby("year").collision_count.sum()
    fig, ax = plt.subplots(figsize=(10, 4.25), layout="constrained")
    ax.plot(annual.index, annual, color="#17635e", linewidth=2)
    ax.set(title="Police-reported injury collisions in Great Britain", xlabel="Collision year",
           ylabel="Reported collisions")
    ax.grid(axis="y", alpha=.22)
    fig.savefig(args.figures / "gb_annual_collisions.png", dpi=180)
    plt.close(fig)
    print(json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
