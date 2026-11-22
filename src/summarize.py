"""Produce count, severity, coverage and fixed-grid tables from prepared STATS19 data."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
import pyarrow.parquet as pq


LAT_STEP = 0.01
LON_STEP = 0.015
COLS = [
    "collision_date", "year", "month", "weekday", "hour", "authority", "latitude",
    "longitude", "valid_geo", "severity", "ksi", "adjusted_ksi", "number_of_casualties",
    "road_type", "urban_or_rural_area", "weather_conditions", "light_conditions",
    "road_surface_conditions", "snapshot_sha256",
]


def measures(frame):
    frame = frame.copy()
    frame["collision_count"] = 1
    frame["fatal_count"] = frame.severity.eq(1).fillna(False).astype(int)
    frame["severity_known"] = frame.ksi.notna().astype(int)
    frame["recorded_ksi"] = frame.ksi.fillna(0).astype(int)
    comparable = frame.adjusted_ksi.where(frame.year.ge(2005))
    frame["adjusted_ksi_known"] = comparable.notna().astype(int)
    frame["adjusted_ksi_sum"] = comparable.fillna(0)
    frame["casualty_count_known"] = frame.number_of_casualties.notna().astype(int)
    frame["casualties"] = frame.number_of_casualties.fillna(0).astype(int)
    return frame


METRICS = ["collision_count", "fatal_count", "severity_known", "recorded_ksi",
           "adjusted_ksi_known", "adjusted_ksi_sum", "casualty_count_known", "casualties", "valid_geo"]


def summarize(frame, keys, metrics=METRICS):
    return frame.groupby(keys, sort=False, dropna=False)[metrics].sum().reset_index()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet")
    parser.add_argument("quality", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compact-to", type=Path, help="Write one compact Parquet file per month")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    audit = json.loads(args.quality.read_text(encoding="utf-8"))
    digest = audit["snapshot_sha256"]
    input_data = ds.dataset(args.parquet, format="parquet", partitioning="hive")
    if args.compact_to:
        args.compact_to.mkdir(parents=True, exist_ok=False)
    period = {"year": 2024, "end": 2025, "first_model_year": 2021}
    groupings = {
        "national_month": ["year", "month"],
        "authority_month": ["year", "month", "authority"],
        "road_context_year": ["year", "authority", "urban_or_rural_area", "road_type"],
        "authority_day": ["collision_date", "authority"],
        "authority_day_hour": ["collision_date", "authority", "weekday", "hour"],
        "weekday_hour": ["authority", "weekday", "hour"],
        "urban_rural_month": ["year", "month", "urban_or_rural_area"],
        "conditions": ["condition", "code"],
        "grid_month": ["year", "month", "grid_lat", "grid_lon"],
        "grid_day": ["collision_date", "authority", "grid_lat", "grid_lon"],
    }
    results = {name: [] for name in groupings}
    development_origins = []
    grid_metrics = ["collision_count", "severity_known", "recorded_ksi", "casualties"]
    first_year, last_year = int(audit["min_date"][:4]), int(audit["max_date"][:4])
    for year in range(first_year, last_year + 1):
        arrow = input_data.to_table(columns=None if args.compact_to else COLS, filter=ds.field("year") == year)
        if not arrow.num_rows:
            continue
        if args.compact_to:
            for month in range(1, 13):
                partition = arrow.filter(ds.field("month") == month)
                if not partition.num_rows:
                    continue
                folder = args.compact_to / f"year={year}" / f"month={month}"
                folder.mkdir(parents=True, exist_ok=True)
                with (folder / "collisions.parquet").open("xb") as stream:
                    pq.write_table(partition.drop_columns(["year", "month"]), stream, compression="snappy")
        frame = arrow.select(COLS).to_pandas()
        if not frame.snapshot_sha256.eq(digest).all():
            raise ValueError("Prepared data mixes snapshot versions")
        frame = measures(frame)
        for key in ("national_month", "authority_month", "road_context_year"):
            results[key].append(summarize(frame, groupings[key]))
        recent = frame[frame.year.between(period["year"], period["end"])]
        if not recent.empty:
            for key in ("authority_day", "authority_day_hour", "weekday_hour", "urban_rural_month"):
                results[key].append(summarize(recent, groupings[key]))
            for column in ("weather_conditions", "light_conditions", "road_surface_conditions"):
                condition = recent.assign(condition=column, code=recent[column].fillna("missing"))
                results["conditions"].append(summarize(condition, groupings["conditions"]))
        geo = frame[frame.valid_geo & frame.year.ge(period["first_model_year"])].copy()
        if not geo.empty:
            geo["grid_lat"] = np.floor(geo.latitude / LAT_STEP).astype(int)
            geo["grid_lon"] = np.floor(geo.longitude / LON_STEP).astype(int)
            results["grid_month"].append(summarize(geo, groupings["grid_month"], grid_metrics))
            if year < period["year"]:
                authority = geo.authority.astype("string")
                nation = (authority.where(authority.str.fullmatch(r"[ESW]\d{8}", na=False)).str[0]
                          .map({"E": "England", "S": "Scotland", "W": "Wales"}).fillna("Unknown"))
                development_origins.append(summarize(geo.assign(nation=nation),
                                                      ["grid_lat", "grid_lon", "nation"], ["collision_count"]))
            geo = geo[geo.year.between(period["year"], period["end"])]
            if not geo.empty:
                results["grid_day"].append(summarize(geo, groupings["grid_day"], grid_metrics))
        print(f"Summarized {year}: {len(frame):,} collisions", flush=True)

    if development_origins:
        origins = summarize(pd.concat(development_origins, ignore_index=True),
                            ["grid_lat", "grid_lon", "nation"], ["collision_count"])
        origins = origins.sort_values(["grid_lat", "grid_lon", "collision_count", "nation"],
                                      ascending=[True, True, False, True])
        origins.drop_duplicates(["grid_lat", "grid_lon"]).assign(snapshot_sha256=digest).to_csv(
            args.output / "grid_development_nation.csv", index=False)
    tables = {}
    for name, pieces in results.items():
        if not pieces:
            continue
        metrics = grid_metrics if name.startswith("grid_") else METRICS
        table = summarize(pd.concat(pieces, ignore_index=True), groupings[name], metrics)
        table["recorded_ksi_share"] = table.recorded_ksi.div(table.severity_known.where(table.severity_known.ne(0)))
        if "adjusted_ksi_known" in table:
            table["adjusted_ksi_share_among_covered"] = table.adjusted_ksi_sum.div(
                table.adjusted_ksi_known.where(table.adjusted_ksi_known.ne(0)))
        table["snapshot_sha256"] = digest
        table.sort_values(groupings[name]).to_csv(args.output / f"{name}.csv", index=False)
        tables[name] = table
    national = tables["national_month"]
    total = int(national.collision_count.sum())
    for name in ("national_month", "authority_month", "road_context_year"):
        if int(tables[name].collision_count.sum()) != audit["clean_rows"]:
            raise ValueError(f"{name}: collision total fails reconciliation")
    recent_valid_geo = int(national.loc[national.year.between(period["year"], period["end"]), "valid_geo"].sum())
    if int(tables["grid_day"].collision_count.sum()) != recent_valid_geo:
        raise ValueError("Recent grid total does not reconcile to valid-coordinate collisions")
    recent_total = int(national.loc[national.year.between(period["year"], period["end"]), "collision_count"].sum())
    for name in ("authority_day", "authority_day_hour", "weekday_hour", "urban_rural_month"):
        if int(tables[name].collision_count.sum()) != recent_total:
            raise ValueError(f"{name}: recent collision total fails reconciliation")
    periods = pd.period_range(f"{national.year.min()}-01", f"{national.year.max()}-12", freq="M")
    expected = pd.DataFrame({"year": periods.year, "month": periods.month})
    coverage = expected.merge(national[["year", "month", "collision_count", "valid_geo"]], how="left")
    coverage["geo_share"] = coverage.valid_geo.div(coverage.collision_count)
    coverage["source_status"] = np.where(coverage.collision_count.notna(), "present_in_final_release", "missing")
    end_date = pd.Timestamp(audit["max_date"])
    if not end_date.is_month_end:
        coverage.loc[coverage.year.eq(end_date.year) & coverage.month.eq(end_date.month),
                     "source_status"] = "partial_last_month"
    coverage["snapshot_sha256"] = digest
    coverage.to_csv(args.output / "monthly_coverage.csv", index=False)
    print(f"{total:,} clean records across {len(national)} observed months; "
          f"{recent_valid_geo:,} valid-coordinate records in the reporting window", flush=True)


if __name__ == "__main__":
    main()
