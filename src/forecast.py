"""Backtest one-month grid-level collision count forecasts on a frozen release."""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


KEY = ["grid_lat", "grid_lon"]
FEATURES = ["lag1", "last3", "last12", "lag12", "casualties_last3", "sin_month", "cos_month", *KEY]


def make_panel(data, months, candidates):
    index = pd.MultiIndex.from_tuples(
        ((lat, lon, month) for lat, lon in candidates for month in months), names=[*KEY, "period"])
    panel = data.set_index([*KEY, "period"])[["collision_count", "casualties"]].reindex(index)
    # All historical months passed the release coverage test. Future truth stays missing.
    historical = panel.index.get_level_values("period") < months[-1]
    panel.loc[historical] = panel.loc[historical].fillna(0)
    count = panel.groupby(level=KEY, sort=False).collision_count
    casualty = panel.groupby(level=KEY, sort=False).casualties
    panel["lag1"] = count.shift(1)
    panel["lag12"] = count.shift(12)
    panel["last3"] = count.transform(lambda s: s.shift().rolling(3).mean())
    panel["last12"] = count.transform(lambda s: s.shift().rolling(12).mean())
    panel["casualties_last3"] = casualty.transform(lambda s: s.shift().rolling(3).mean())
    panel = panel.reset_index()
    angle = (panel.period.dt.month - 1) * 2 * np.pi / 12
    panel["sin_month"], panel["cos_month"] = np.sin(angle), np.cos(angle)
    return panel.dropna(subset=FEATURES)


def predict(train, target):
    models = {
        "poisson": make_pipeline(StandardScaler(), PoissonRegressor(alpha=0.1, max_iter=250)),
        "poisson_boosting": HistGradientBoostingRegressor(
            loss="poisson", max_iter=80, max_leaf_nodes=15, min_samples_leaf=50,
            early_stopping=False, random_state=42),
    }
    values = {"previous_month": target.lag1, "trailing_12_mean": target.last12,
              "same_month_last_year": target.lag12}
    for name, model in models.items():
        model.fit(train[FEATURES], train.collision_count)
        values[name] = model.predict(target[FEATURES])
    return values


def rank(frame, column):
    return frame.sort_values([column, *KEY], ascending=[False, True, True]).head(10)


def error_breakdown(predictions, cells):
    detail = predictions.merge(cells, on=KEY, validate="many_to_one")
    detail["absolute_error"] = (detail.predicted - detail.collision_count).abs()
    detail["zero_baseline_error"] = detail.collision_count
    for field in ("nation", "development_frequency"):
        groups = detail.groupby(["phase", "model", field], as_index=False, observed=True).agg(
            grid_months=("collision_count", "size"), actual_collisions=("collision_count", "sum"),
            mae=("absolute_error", "mean"), zero_baseline_mae=("zero_baseline_error", "mean"),
            mean_predicted=("predicted", "mean"), mean_actual=("collision_count", "mean"))
        groups["mean_error"] = groups.mean_predicted - groups.mean_actual
        yield groups.rename(columns={field: "group"}).assign(group_type=field)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = pd.read_csv(args.tables / "grid_month.csv")
    coverage = pd.read_csv(args.tables / "monthly_coverage.csv")
    data["period"] = pd.PeriodIndex.from_fields(year=data.year, month=data.month, freq="M")
    observed = coverage[coverage.source_status.eq("present_in_final_release")]
    present = set(pd.PeriodIndex.from_fields(year=observed.year, month=observed.month, freq="M"))
    if not present or max(present) < pd.Period("2025-12", "M"):
        raise ValueError("This evaluation requires finalized observations through December 2025")
    projection_month = max(present) + 1
    months = pd.period_range("2021-01", projection_month, freq="M")
    digest = data.snapshot_sha256.unique()
    if not set(months[:-1]).issubset(present) or len(digest) != 1 or set(coverage.snapshot_sha256) != set(digest):
        raise ValueError("The forecast requires a consistent release and contiguous finalized months since 2021")
    activity = data[data.period.lt("2024-01")].groupby(KEY).collision_count.sum().sort_index()
    candidates = activity[activity.ge(12)].index
    if len(candidates) < 10:
        raise ValueError("Fewer than 10 candidate cells in the frozen development panel")
    panel = make_panel(data[data.period.lt(projection_month)], months, candidates)
    nation = pd.read_csv(args.tables / "grid_development_nation.csv")
    if set(nation.snapshot_sha256) != set(digest):
        raise ValueError("Grid nation assignments must come from the same snapshot")
    cells = (activity.loc[candidates].rename("development_count").reset_index()
             .merge(nation[[*KEY, "nation"]], on=KEY, how="left", validate="one_to_one"))
    if cells.nation.isna().any():
        raise ValueError("A candidate cell lacks a development-period nation assignment")
    cells["development_frequency"] = pd.cut(cells.development_count, bins=[11, 23, 47, np.inf],
                                             labels=["12–23", "24–47", "48+"])
    args.output.mkdir(parents=True, exist_ok=True)
    scores, details, all_predictions = [], [], []
    selected = None
    for month in [*pd.period_range("2024-01", "2025-12", freq="M"), projection_month]:
        phase = "projection" if month == projection_month else "validation" if month.year == 2024 else "test"
        train = panel[panel.period.lt(month)]
        target = panel[panel.period.eq(month)][[*FEATURES, "collision_count"]].copy()
        if phase == "test" and selected is None:
            val = pd.DataFrame(scores).groupby("model").mae.mean().sort_index()
            selected = str(val.idxmin())
        predictions = predict(train, target)
        dates = {"phase": phase, "forecast_data_cutoff": str((month - 1).end_time.date()),
                 "target_month": str(month), "horizon_months": 1, "snapshot_sha256": digest[0]}
        gb_actual = data.loc[data.period.eq(month)]
        real_gb_count = int(gb_actual.collision_count.sum())
        actual_top = rank(gb_actual[gb_actual.collision_count.gt(0)], "collision_count")
        actual_ids = set(actual_top[KEY].itertuples(index=False, name=None))
        for model, pred in predictions.items():
            if phase == "projection" and model != selected:
                continue
            result = target[[*KEY, "collision_count"]].assign(predicted=np.asarray(pred))
            top = rank(result, "predicted")
            detail = top.assign(model=model, **dates)
            detail["rank"] = range(1, len(detail) + 1)
            details.append(detail)
            if phase == "projection":
                result.assign(model=model, **dates).drop(columns="collision_count").to_csv(
                    args.output / f"projection_{month.year}_{month.month:02d}.csv", index=False)
                continue
            all_predictions.append(result.assign(model=model, **dates))
            predicted_ids = set(top[KEY].itertuples(index=False, name=None))
            error = result.predicted - result.collision_count
            scores.append(dict(model=model, **dates, mae=error.abs().mean(), rmse=np.sqrt(error.pow(2).mean()),
                               top10_overlap=len(predicted_ids & actual_ids) / len(actual_ids) if actual_ids else np.nan,
                               top10_gb_geo_coverage=top.collision_count.sum() / real_gb_count,
                               candidate_gb_geo_coverage=result.collision_count.sum() / real_gb_count,
                               actual_candidate_total=result.collision_count.sum(),
                               predicted_candidate_total=result.predicted.sum()))
        print(phase, month, len(target), flush=True)
    summary = pd.DataFrame(scores)
    summary.to_csv(args.output / "monthly_scores.csv", index=False)
    summary.groupby(["phase", "model"])[["mae", "rmse", "top10_overlap", "top10_gb_geo_coverage",
                                         "candidate_gb_geo_coverage"]].mean().to_csv(args.output / "model_comparison.csv")
    pd.concat(details, ignore_index=True).to_csv(args.output / "top10_by_month.csv", index=False)
    predictions = pd.concat(all_predictions, ignore_index=True)
    with (args.output / "backtest_predictions.csv.gz").open("wb") as packed:
        with gzip.GzipFile(filename="", mode="wb", fileobj=packed, mtime=0) as stream:
            predictions.to_csv(stream, index=False)
    breakdown = pd.concat(error_breakdown(predictions, cells), ignore_index=True)
    breakdown.assign(snapshot_sha256=digest[0]).to_csv(args.output / "error_breakdown.csv", index=False)
    protocol = dict(selected_on_validation_mae=selected, development_data="2021–2023",
                    validation="2024", test="2025", cells=len(candidates), minimum_development_count=12,
                    error_groups="Dominant nation among 2021–2023 collision records and development-period cell counts",
                    projection_target_month=str(projection_month),
                    notes="Expanding one-month event-date backtest on a finalized snapshot. Does not simulate DfT publication lag.",
                    actual_projection_available=False)
    (args.output / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
