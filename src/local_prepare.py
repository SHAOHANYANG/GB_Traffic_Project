"""Run the collision preparation locally when a Spark session is unavailable."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


CODES = (
    "local_authority_district", "local_authority_ons_district", "local_authority_highway_current",
    "road_type", "urban_or_rural_area", "weather_conditions", "light_conditions",
    "road_surface_conditions",
)
COUNTS = ("number_of_vehicles", "number_of_casualties")
INPUT = (
    "collision_index", "collision_year", "date", "time", "latitude", "longitude",
    "collision_severity", "collision_adjusted_severity_serious", *COUNTS, *CODES,
)


def prepare(frame, seen, audit, digest):
    ids = frame.pop("collision_index").str.strip()
    dates = pd.to_datetime(frame.pop("date"), format="%d/%m/%Y", errors="coerce")
    years = pd.to_numeric(frame.pop("collision_year"), errors="coerce")
    has_id = ids.notna() & ids.ne("")
    has_date = dates.notna()
    valid = has_id & has_date & years.eq(dates.dt.year)
    audit.update(raw_rows=len(ids), missing_id=int((~has_id).sum()),
                 bad_date=int((has_id & ~has_date).sum()),
                 year_mismatch=int((has_id & has_date & ~years.eq(dates.dt.year).fillna(False)).sum()))
    frame = frame.loc[valid.fillna(False)].copy()
    ids = ids.loc[frame.index]
    unique = ~ids.duplicated() & ~ids.map(seen.__contains__)
    audit["removed_duplicate_ids"] += int((~unique).sum())
    frame = frame.loc[unique].copy()
    ids = ids.loc[frame.index]
    seen.update(ids)
    dates = dates.loc[frame.index]

    out = pd.DataFrame(index=frame.index)
    out["collision_id"] = ids
    out["collision_date"] = dates
    out["year"] = dates.dt.year.astype("int32")
    out["month"] = dates.dt.month.astype("int32")
    out["weekday"] = dates.dt.weekday.astype("Int32") + 1
    out["hour"] = pd.to_numeric(frame["time"].str.extract(r"^([01]\d|2[0-3]):[0-5]\d$", expand=False),
                                errors="coerce").astype("Int32")
    for col in CODES:
        out[col] = frame[col].str.strip()
    ons = out["local_authority_ons_district"]
    legacy = out["local_authority_district"]
    out["authority"] = ons.where(ons.str.fullmatch(r"[ESW]\d{8}").fillna(False),
                                 ("legacy:" + legacy).where(legacy.str.fullmatch(r"[1-9]\d*").fillna(False), "UNKNOWN"))
    for col in ("latitude", "longitude"):
        out[col] = pd.to_numeric(frame[col], errors="coerce").astype("float64")
    out["valid_geo"] = out.latitude.between(49, 61.5) & out.longitude.between(-9, 3)
    for col in COUNTS:
        value = pd.to_numeric(frame[col], errors="coerce")
        out[col] = value.where(value.ge(0) & value.mod(1).eq(0)).astype("Int32")
    severity = pd.to_numeric(frame["collision_severity"], errors="coerce")
    out["severity"] = severity.where(severity.isin([1, 2, 3])).astype("Int32")
    out["ksi"] = out.severity.le(2).astype("Int32")
    adjustment = pd.to_numeric(frame["collision_adjusted_severity_serious"], errors="coerce")
    valid_adjustment = out.year.ge(2005) & out.severity.isin([2, 3]) & adjustment.between(0, 1)
    out["adjusted_ksi"] = adjustment.where(valid_adjustment).mask(out.severity.eq(1).fillna(False), 1.0).astype("float64")
    out["snapshot_sha256"] = digest
    audit.update(clean_rows=len(out), invalid_geo=int((~out.valid_geo).sum()),
                 unknown_authority=int(out.authority.eq("UNKNOWN").sum()),
                 legacy_authority=int(out.authority.str.startswith("legacy:").sum()),
                 missing_hour=int(out.hour.isna().sum()), missing_severity=int(out.severity.isna().sum()))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("parquet", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    item = next(row for row in json.loads(args.manifest.read_text(encoding="utf-8")) if row["name"] == args.raw.name)
    if item["bytes"] != args.raw.stat().st_size:
        raise ValueError("Input does not match the snapshot manifest")
    with args.raw.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != item["sha256"]:
            raise ValueError("Input SHA-256 does not match the snapshot manifest")
    args.parquet.mkdir(parents=True, exist_ok=False)
    seen, audit = set(), Counter()
    minimum = maximum = None
    chunks = pd.read_csv(args.raw, usecols=list(INPUT), dtype="string", chunksize=250_000,
                         encoding="utf-8-sig", keep_default_na=False, na_values=[""])
    for i, frame in enumerate(chunks):
        clean = prepare(frame, seen, audit, item["sha256"])
        if not clean.empty:
            lo, hi = clean.collision_date.min().date(), clean.collision_date.max().date()
            minimum = min(minimum, lo) if minimum else lo
            maximum = max(maximum, hi) if maximum else hi
            for (year, month), part in clean.groupby(["year", "month"], sort=False):
                folder = args.parquet / f"year={year}" / f"month={month}"
                folder.mkdir(parents=True, exist_ok=True)
                table = pa.Table.from_pandas(part.drop(columns=["year", "month"]), preserve_index=False)
                with (folder / f"chunk-{i:03d}.parquet").open("xb") as stream:
                    pq.write_table(table, stream, compression="snappy")
        print(f"Chunk {i + 1}: {audit['raw_rows']:,} raw, {audit['clean_rows']:,} clean", flush=True)
    accounted = sum(audit[key] for key in ("missing_id", "bad_date", "year_mismatch", "removed_duplicate_ids", "clean_rows"))
    if audit["raw_rows"] != item["rows"] or accounted != item["rows"] or not minimum:
        raise ValueError(f"Row reconciliation failed: {audit}")
    profile = dict(audit, min_date=str(minimum), max_date=str(maximum), engine="pandas+pyarrow",
                   snapshot_sha256=item["sha256"], duplicate_policy="first valid source row per collision ID")
    args.audit.parent.mkdir(parents=True, exist_ok=True)
    args.audit.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
