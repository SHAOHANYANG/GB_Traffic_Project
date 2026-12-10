"""Shared date, geography and severity calculations for dashboard and exports."""

import numpy as np
import pandas as pd


GRID = ["grid_lat", "grid_lon"]
GB = "Great Britain"


def select(frame, start, end, authority=GB):
    dates = pd.to_datetime(frame.collision_date)
    selected = frame[dates.between(pd.Timestamp(start), pd.Timestamp(end))]
    if authority != GB:
        selected = selected[selected.authority.eq(authority)]
    return selected.copy()


def proportion(count, denominator):
    p = count / denominator.replace(0, np.nan)
    z = 1.959963984540054
    divisor = 1 + z * z / denominator.replace(0, np.nan)
    centre = (p + z * z / (2 * denominator.replace(0, np.nan))) / divisor
    half = z * np.sqrt(p * (1 - p) / denominator.replace(0, np.nan)
                       + z * z / (4 * denominator.replace(0, np.nan) ** 2)) / divisor
    return p, (centre - half).clip(0, 1), (centre + half).clip(0, 1)


def severity_summary(frame, key):
    data = frame.assign(collision_count=1, severity_known=frame.ksi.notna().astype(int),
                        recorded_ksi=frame.ksi.fillna(0).astype(int),
                        adjusted_ksi_known=frame.adjusted_ksi.notna().astype(int),
                        adjusted_ksi_sum=frame.adjusted_ksi.fillna(0))
    columns = ["collision_count", "severity_known", "recorded_ksi", "adjusted_ksi_known", "adjusted_ksi_sum"]
    result = data.groupby(key, dropna=False, as_index=False)[columns].sum()
    result["ksi_share"], result["ci_low"], result["ci_high"] = proportion(result.recorded_ksi, result.severity_known)
    result["adjusted_ksi_share"] = result.adjusted_ksi_sum / result.adjusted_ksi_known.replace(0, np.nan)
    return result


def hotspot_counts(frame):
    geo = frame[frame.valid_geo].copy()
    geo["grid_lat"] = np.floor(geo.latitude / .01).astype(int)
    geo["grid_lon"] = np.floor(geo.longitude / .015).astype(int)
    ranks = (geo.groupby(GRID).size().rename("collision_count").reset_index()
             .sort_values(["collision_count", *GRID], ascending=[False, True, True]).head(10))
    ranks["rank"] = range(1, len(ranks) + 1)
    ranks["latitude"] = (ranks.grid_lat + .5) * .01
    ranks["longitude"] = (ranks.grid_lon + .5) * .015
    return ranks


def projected_hotspots(frame):
    top = frame.sort_values(["predicted", *GRID], ascending=[False, True, True]).head(10)
    return top.assign(rank=range(1, len(top) + 1),
                      latitude=(top.grid_lat + .5) * .01,
                      longitude=(top.grid_lon + .5) * .015)
