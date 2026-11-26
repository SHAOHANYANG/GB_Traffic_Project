"""Estimate calendar-month adjusted count changes with quasi-Poisson uncertainty."""

import argparse
import calendar
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, false_discovery_control
import statsmodels.api as sm


def estimate(group):
    annual = group.groupby("year").collision_count.sum()
    base = dict(count_2024=int(annual.get(2024, 0)), count_2025=int(annual.get(2025, 0)))
    if len(group) != 24 or set(group.year) != {2024, 2025}:
        return base | dict(status="incomplete_authority_period")
    if min(base.values()) < 100:
        return base | dict(status="insufficient_counts")
    dummy = pd.get_dummies(group.month.astype(str), prefix="month", drop_first=True, dtype=float)
    design = sm.add_constant(pd.concat([group.year.eq(2025).astype(float).rename("is_2025"), dummy], axis=1))
    days = np.array([calendar.monthrange(int(y), int(m))[1] for y, m in zip(group.year, group.month)])
    fit = sm.GLM(group.collision_count, design, family=sm.families.Poisson(), offset=np.log(days)).fit()
    dispersion = float(fit.pearson_chi2 / fit.df_resid)
    effect = float(fit.params["is_2025"])
    se = float(fit.bse["is_2025"] * np.sqrt(max(1, dispersion)))
    return base | dict(status="estimated", rate_ratio=np.exp(effect), ci_low=np.exp(effect - 1.96 * se),
                       ci_high=np.exp(effect + 1.96 * se), p_value=2 * norm.sf(abs(effect / se)),
                       pearson_dispersion=dispersion, residual_df=int(fit.df_resid))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", type=Path)
    args = parser.parse_args()
    data = pd.read_csv(args.tables / "regional_month.csv")
    digest, = data.snapshot_sha256.unique()
    estimates = []
    for (scope, region), group in data.groupby(["scope", "region"]):
        group = group.sort_values(["year", "month"]).reset_index(drop=True)
        estimates.append(dict(scope=scope, region=region, **estimate(group)))
    result = pd.DataFrame(estimates)
    result["q_value"] = np.nan
    result["q_value_by"] = np.nan
    for scope, groups in result[result.status.eq("estimated")].groupby("scope"):
        result.loc[groups.index, "q_value"] = false_discovery_control(groups.p_value.to_numpy())
        result.loc[groups.index, "q_value_by"] = false_discovery_control(groups.p_value.to_numpy(), method="by")
    result["snapshot_sha256"] = digest
    result.to_csv(args.tables / "regional_trend_statistics.csv", index=False)
    protocol = dict(method="Poisson log link with year indicator, calendar-month fixed effects and log calendar-days offset",
                    uncertainty="Pearson quasi-Poisson variance with scale at least one, normal Wald intervals",
                    multiplicity="Benjamini-Hochberg and dependence-conservative Benjamini-Yekutieli sensitivity within each scope family",
                    window="2024-01 through 2025-12", minimum_count_each_year=100,
                    limitations="24 observations per series. Residual time dependence, boundary changes and reporting changes remain. Estimates describe reported daily counts without traffic-exposure denominators.",
                    estimated=int(result.status.eq("estimated").sum()), snapshot_sha256=digest)
    (args.tables / "trend_statistics_protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    print(result[result.scope.isin(["national", "country", "urban_rural"])].to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
