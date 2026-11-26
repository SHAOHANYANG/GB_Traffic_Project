"""Reconcile the dashboard details, supplements, model outputs and aggregate tables."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def validate(output):
    quality = json.loads((output / "data_quality.json").read_text(encoding="utf-8"))
    sha = quality["snapshot_sha256"]
    tables = output / "tables"
    national = pd.read_csv(tables / "national_month.csv")
    authority = pd.read_csv(tables / "authority_month.csv")
    if any(set(frame.snapshot_sha256) != {sha} for frame in (national, authority)):
        raise ValueError("National and authority tables use different snapshots")
    if national.collision_count.sum() != quality["clean_rows"]:
        raise ValueError("The national total differs from the input quality report")
    keys = ["year", "month"]
    counts = ["collision_count", "fatal_count", "severity_known", "recorded_ksi", "adjusted_ksi_known",
              "adjusted_ksi_sum", "casualty_count_known", "casualties", "valid_geo"]
    pd.testing.assert_frame_equal(national.set_index(keys)[counts].sort_index(),
                                  authority.groupby(keys)[counts].sum().sort_index(), check_dtype=False,
                                  atol=1e-6, rtol=1e-10)
    checked = ["national and authority monthly reconciliation"]
    detail_path = tables / "dashboard_collisions.parquet"
    if detail_path.is_file():
        detail = pd.read_parquet(detail_path)
        if detail.collision_id.duplicated().any() or set(detail.snapshot_sha256) != {sha}:
            raise ValueError("Dashboard collision IDs are duplicated or have a different snapshot")
        daily = pd.read_csv(tables / "authority_day.csv", parse_dates=["collision_date"], dtype={"authority": "string"})
        from summarize import measures

        observed = measures(detail).groupby(["collision_date", "authority"])[counts].sum().sort_index()
        expected = daily.set_index(["collision_date", "authority"])[counts].sort_index()
        pd.testing.assert_frame_equal(observed, expected, check_dtype=False, atol=1e-6, rtol=1e-10)
        spatial = pd.read_csv(tables / "grid_day.csv", parse_dates=["collision_date"], dtype={"authority": "string"})
        pd.testing.assert_series_equal(spatial.groupby(["collision_date", "authority"]).collision_count.sum().sort_index(),
                                       expected.valid_geo[expected.valid_geo.gt(0)].rename("collision_count"), check_dtype=False)
        join_quality = json.loads((tables / "analysis_quality.json").read_text(encoding="utf-8"))["join_quality"]
        for kind, unique_keys in (("casualty", ["collision_id", "vehicle_reference", "casualty_reference"]),
                                  ("vehicle", ["collision_id", "vehicle_reference"])):
            supplement = pd.read_parquet(tables / f"dashboard_{kind}.parquet")
            if set(supplement.snapshot_sha256) != {sha} or supplement.duplicated(unique_keys).any():
                raise ValueError(f"Invalid {kind} snapshot or duplicate keys")
            if len(supplement) != join_quality[kind]["matched"]:
                raise ValueError(f"The {kind} detail count differs from its join audit")
            context = supplement.merge(detail[["collision_id", "collision_date", "authority"]], on="collision_id",
                                       how="left", validate="many_to_one", suffixes=("", "_collision"))
            if (context.collision_date_collision.isna().any()
                    or not context.collision_date.eq(context.collision_date_collision).all()
                    or not context.authority.eq(context.authority_collision).all()):
                raise ValueError(f"The {kind} date or geography disagrees with its collision")
        checked.extend(["all nine collision-day-authority measures and mapped totals",
                        "supplement unique keys, dates, geography, join counts and snapshot"])
    protocol = json.loads((output / "models/protocol.json").read_text(encoding="utf-8"))
    projections = list((output / "models").glob("projection_*.csv"))
    if len(projections) != 1:
        raise ValueError("A release requires exactly one active projection")
    projection = pd.read_csv(projections[0])
    if (set(projection.snapshot_sha256) != {sha} or not np.isfinite(projection.predicted).all()
            or projection.predicted.lt(0).any() or projection.duplicated(["grid_lat", "grid_lon"]).any()
            or len(projection) != protocol["cells"]):
        raise ValueError("Projection values or candidate cells are invalid")
    models = pd.read_csv(output / "models/model_comparison.csv")
    if models[["mae", "rmse"]].isna().any().any() or models[["mae", "rmse"]].lt(0).any().any():
        raise ValueError("The model evaluation contains invalid scores")
    scores = pd.read_csv(output / "models/monthly_scores.csv")
    if (set(scores.snapshot_sha256) != {sha} or scores.duplicated(["phase", "model", "target_month"]).any()
            or scores.horizon_months.ne(1).any() or len(scores) != 120):
        raise ValueError("The monthly backtest must retain five methods over 24 targets")
    metrics = ["mae", "rmse", "top10_overlap", "top10_gb_geo_coverage", "candidate_gb_geo_coverage"]
    if not np.isfinite(scores[metrics].to_numpy()).all() or scores[metrics].lt(0).any().any():
        raise ValueError("The monthly backtest has non-finite or negative metrics")
    if scores[metrics[2:]].gt(1).any().any():
        raise ValueError("A backtest coverage proportion exceeds one")
    pd.testing.assert_frame_equal(models.set_index(["phase", "model"])[metrics].sort_index(),
                                  scores.groupby(["phase", "model"])[metrics].mean().sort_index(),
                                  check_dtype=False, atol=1e-10, rtol=1e-10)
    expected_targets = {"validation": set(pd.period_range("2024-01", "2024-12", freq="M").astype(str)),
                        "test": set(pd.period_range("2025-01", "2025-12", freq="M").astype(str))}
    if set(scores.phase) != set(expected_targets):
        raise ValueError("The historical evaluation phases are not fixed to 2024 and 2025")
    methods = {"previous_month", "trailing_12_mean", "same_month_last_year", "poisson", "poisson_boosting"}
    if set(scores.model) != methods:
        raise ValueError("A historical baseline or learned method is absent")
    for (phase, method), group in scores.groupby(["phase", "model"]):
        if set(group.target_month) != expected_targets[phase]:
            raise ValueError(f"Incomplete target months for {phase}/{method}")
    cutoffs = pd.to_datetime(scores.forecast_data_cutoff)
    targets = pd.to_datetime(scores.target_month)
    if not (cutoffs.dt.to_period("M") + 1).eq(targets.dt.to_period("M")).all():
        raise ValueError("A forecast cutoff does not precede its one-month target")
    winner = models[models.phase.eq("validation")].sort_values("model").set_index("model").mae.idxmin()
    if protocol["selected_on_validation_mae"] != winner or set(projection.model) != {winner}:
        raise ValueError("The projection method does not match validation-only model selection")
    if (set(projection.target_month) != {protocol["projection_target_month"]}
            or projection.horizon_months.ne(1).any()):
        raise ValueError("Projection targets or horizons differ from the declared protocol")
    checked.append("unique non-negative projection and valid evaluation scores")
    return dict(snapshot_sha256=sha, clean_rows=int(quality["clean_rows"]), passed=True, checks=checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = validate(args.output)
    (args.output / "bundle_validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
