"""Export the release as a standalone HTML dashboard with local date and geography filters."""

import argparse
import base64
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
from authority_names import load_authority_names, load_authority_notes, historical_links
from dashboard_data import projected_hotspots


def serializable(frame):
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def payload(output):
    tables = output / "tables"
    quality = json.loads((output / "data_quality.json").read_text(encoding="utf-8"))
    sha = quality["snapshot_sha256"]
    collisions = pd.read_parquet(tables / "dashboard_collisions.parquet")
    if set(collisions.snapshot_sha256) != {sha} or collisions.collision_id.duplicated().any():
        raise ValueError("Dashboard details contain duplicate IDs or the wrong snapshot")
    collisions["collision_date"] = pd.to_datetime(collisions.collision_date).dt.strftime("%Y-%m-%d")
    collisions["grid_lat"] = np.floor(collisions.latitude.where(collisions.valid_geo) / .01).astype("Int64")
    collisions["grid_lon"] = np.floor(collisions.longitude.where(collisions.valid_geo) / .015).astype("Int64")
    fields = ["collision_date", "authority", "grid_lat", "grid_lon", "severity", "number_of_casualties", "weekday", "hour",
              "weather_conditions_label", "light_conditions_label", "road_surface_conditions_label", "road_type_label",
              "urban_or_rural_area_label", "adjusted_ksi"]
    result = dict(sha=sha, latest=quality["max_date"], start=collisions.collision_date.min(), end=collisions.collision_date.max(),
                  authorities=sorted(collisions.authority.unique().tolist()), fields=fields,
                  collisions=json.loads(collisions[fields].to_json(orient="values")))
    result["authority_names"] = load_authority_names(tables)
    result["authority_notes"] = load_authority_notes()
    for kind, key in (("casualty", "casualties"), ("vehicle", "vehicles")):
        frame = pd.read_parquet(tables / f"dashboard_{kind}.parquet")
        if set(frame.snapshot_sha256) != {sha}:
            raise ValueError(f"The {kind} supplement uses the wrong snapshot")
        frame["collision_date"] = pd.to_datetime(frame.collision_date).dt.strftime("%Y-%m-%d")
        frame["outcome"] = pd.to_numeric(frame.casualty_severity, errors="coerce") if kind == "casualty" else np.nan
        result[key] = json.loads(frame[["collision_date", "authority", "category_label", "outcome"]].to_json(orient="values"))
    history = pd.read_csv(tables / "road_context_year_decoded.csv")
    if set(history.snapshot_sha256) != {sha}:
        raise ValueError("Historical data uses the wrong snapshot")
    result["historical_links"] = historical_links(history, result["authority_names"])
    histories = []
    for kind in ("road_type_label", "urban_or_rural_area_label"):
        for scope in ("national", "authority"):
            keys = ["year", kind] if scope == "national" else ["year", "authority", kind]
            frame = history.groupby(keys, as_index=False).collision_count.sum().rename(columns={kind: "category", "collision_count": "collisions"})
            if scope == "national":
                frame["scope"] = "Great Britain"
            else:
                frame = frame.rename(columns={"authority": "scope"})
            frame["kind"] = kind
            histories.append(frame)
    result["history"] = serializable(pd.concat(histories, ignore_index=True))
    for key, filename in (("changes", "hotspot_changes.csv"), ("trends", "regional_trend_statistics.csv")):
        frame = pd.read_csv(tables / filename)
        if set(frame.snapshot_sha256) != {sha}:
            raise ValueError(f"The {key} table uses the wrong snapshot")
        result[key] = serializable(frame.drop(columns="snapshot_sha256"))
    models = output / "models"
    comparison = pd.read_csv(models / "model_comparison.csv")
    result["forecast"] = serializable(comparison[comparison.phase.eq("test")].sort_values("mae"))
    projection, = models.glob("projection_*.csv")
    projection = pd.read_csv(projection)
    if set(projection.snapshot_sha256) != {sha}:
        raise ValueError("Forecast projection uses the wrong snapshot")
    result["target"], = projection.target_month.unique()
    result["cutoff"], = projection.forecast_data_cutoff.unique()
    result["projection"] = serializable(projected_hotspots(projection))
    return result


def export(output, destination):
    source = Path(__file__).resolve().parent
    data = payload(output)
    compressed = base64.b64encode(gzip.compress(json.dumps(data, ensure_ascii=False, allow_nan=False,
                                                         separators=(",", ":")).encode("utf-8"), mtime=0)).decode()
    template = (source / "dashboard_offline.html").read_text(encoding="utf-8")
    plotting = (source / "vendor/plotly-en.min.js").read_text(encoding="utf-8")
    page = (template.replace("__PLOTLY__", plotting).replace("__PAYLOAD__", compressed)
            .replace("__APPLICATION__", (source / "dashboard_offline.js").read_text(encoding="utf-8")))
    destination.write_text(page, encoding="utf-8")
    return dict(snapshot_sha256=data["sha"], records=len(data["collisions"]), bytes=destination.stat().st_size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(export(args.output, args.destination)), flush=True)


if __name__ == "__main__":
    main()
