"""Explore the 2024–2025 GB STATS19 reporting window."""

import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


PROJECT = Path(__file__).resolve().parent
pointer = Path(os.environ.get("GB_STATS19_RELEASE_POINTER", PROJECT / "data" / "releases" / "active.json"))
active = json.loads(pointer.read_text(encoding="utf-8")) if pointer.is_file() else None
OUTPUT = (pointer.parent / active["output"]).resolve() if active else PROJECT / "outputs"
TABLES = OUTPUT / "tables"
GRID = ["grid_lat", "grid_lon"]
GB = "Great Britain"


@st.cache_data
def read_table(path, version, dates):
    data = pd.read_csv(path, parse_dates=list(dates))
    if set(data.snapshot_sha256) != {version}:
        raise ValueError(f"{path.name} does not match the active collision snapshot")
    return data


def load_table(name, version, dates=()):
    return read_table(TABLES / f"{name}.csv", version, dates)


def filtered(data, start, end, authority):
    subset = data[data.collision_date.between(pd.Timestamp(start), pd.Timestamp(end))]
    if authority != GB:
        subset = subset[subset.authority.eq(authority)]
    return subset


st.set_page_config(page_title="Great Britain Road Collisions", layout="wide")
st.title("Great Britain road collisions")
quality_path = OUTPUT / "data_quality.json"
if not (TABLES / "grid_day.csv").is_file() or not quality_path.is_file():
    st.info("Run collision preparation and summarization to load the dashboard.")
    st.stop()
quality = json.loads(quality_path.read_text(encoding="utf-8"))
version = quality["snapshot_sha256"]
if active and active["snapshot_sha256"] != version:
    raise ValueError("The release pointer does not match the selected outputs")
daily = load_table("authority_day", version, ("collision_date",))
spatial = load_table("grid_day", version, ("collision_date",))
st.caption(f"DfT STATS19 · final release through {quality['max_date']} · snapshot {version[:12]}")
st.markdown("Counts describe police-reported injury collisions on public roads.")
minimum, maximum = daily.collision_date.min().date(), daily.collision_date.max().date()
authority = st.sidebar.selectbox("Local authority (reported code)", [GB, *sorted(daily.authority.unique())], key="authority")
dates = st.sidebar.date_input("Collision dates", (minimum, maximum), min_value=minimum, max_value=maximum,
                              key="date_range")
online_basemap = st.sidebar.checkbox("Use online basemap", value=True, key="online_basemap")
if len(dates) != 2:
    st.info("Select both a start date and an end date.")
    st.stop()
start, end = dates
scope = filtered(daily, start, end, authority)
geo = filtered(spatial, start, end, authority)
if scope.empty:
    st.info("No records match these filters in the final release.")
    st.stop()
total = int(scope.collision_count.sum())
known = int(scope.severity_known.sum())
mapped = int(geo.collision_count.sum())
if mapped != int(scope.valid_geo.sum()):
    raise ValueError("Filtered map and total disagree on coordinate coverage")
a, b, c = st.columns(3)
a.metric("Reported collisions", f"{total:,}")
b.metric("Serious or fatal share", f"{scope.recorded_ksi.sum() / known:.1%}" if known else "Unavailable")
c.metric("Mapped collisions", f"{mapped:,} / {total:,}")
st.caption(f"Recorded severity denominator: {known:,} collisions with known severity.")
history, map_tab, context, prediction = st.tabs(["Recent trend", "Hotspots", "National history", "Forecast evaluation"])
with history:
    monthly = scope.assign(month=scope.collision_date.dt.to_period("M").dt.to_timestamp())
    st.line_chart(monthly.groupby("month").collision_count.sum())
    st.caption("First and last months can contain only the dates selected.")
    left, right = st.columns(2)
    left.metric("People injured or killed", f"{int(scope.casualties.sum()):,}")
    right.metric("Collisions with a fatality", f"{int(scope.fatal_count.sum()):,}")
    missing_casualties = total - int(scope.casualty_count_known.sum())
    st.caption(f"Casualty counts unavailable in {missing_casualties:,} selected collisions.")
    if (TABLES / "authority_day_hour.csv").is_file():
        hourly = filtered(load_table("authority_day_hour", version, ("collision_date",)), start, end, authority)
        if int(hourly.collision_count.sum()) != total:
            raise ValueError("Filtered hourly records do not reconcile to daily totals")
        timed = hourly[hourly.hour.notna() & hourly.weekday.notna()]
        if not timed.empty:
            weekday_hour = timed.pivot_table(index="weekday", columns="hour", values="collision_count",
                                           aggfunc="sum", fill_value=0)
            weekday_hour = weekday_hour.reindex(index=range(1, 8), columns=range(24), fill_value=0)
            weekday_hour.index = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            st.plotly_chart(px.imshow(weekday_hour, aspect="auto", color_continuous_scale="Viridis",
                                      labels=dict(x="Hour of day", y="Weekday", color="Collisions")),
                            use_container_width=True)
        st.caption(f"Reported counts by weekday and hour. Excludes {total - int(timed.collision_count.sum()):,} selected collisions with unknown times.")
    st.download_button("Download filtered daily totals", scope.to_csv(index=False), "collision_totals.csv", "text/csv")
with map_tab:
    cells = geo.groupby(GRID, as_index=False).collision_count.sum()
    top = cells.sort_values(["collision_count", *GRID], ascending=[False, True, True]).head(10).copy()
    if top.empty:
        st.info("No collisions with usable coordinates in this selection.")
    else:
        top["latitude"] = (top.grid_lat + .5) * .01
        top["longitude"] = (top.grid_lon + .5) * .015
        top["rank"] = range(1, len(top) + 1)
        chart_options = dict(size="collision_count", color="collision_count", hover_name="rank",
                             height=475, color_continuous_scale="Viridis")
        if online_basemap:
            chart = px.scatter_map(top, lat="latitude", lon="longitude", zoom=5 if authority == GB else 9,
                                   map_style="open-street-map", **chart_options)
        else:
            chart = px.scatter(top, x="longitude", y="latitude", **chart_options)
            st.caption("Hotspot grid centres shown by longitude and latitude.")
        st.plotly_chart(chart, use_container_width=True)
        st.dataframe(top[["rank", *GRID, "collision_count"]], hide_index=True)
        choice = st.selectbox("Hotspot trend", list(top[GRID].itertuples(index=False, name=None)))
        cell = geo[geo.grid_lat.eq(choice[0]) & geo.grid_lon.eq(choice[1])]
        series = cell.groupby("collision_date").collision_count.sum().reindex(pd.date_range(start, end), fill_value=0)
        st.line_chart(series.resample("MS").sum())
        top = top.assign(authority=authority, start=start, end=end, snapshot_sha256=version)
        st.download_button("Download this Top 10", top.to_csv(index=False), "hotspots.csv", "text/csv")
        change_path = TABLES / "hotspot_changes.csv"
        if change_path.is_file():
            change = load_table("hotspot_changes", version)
            result = change[change.scope.eq(authority) & change.grid_lat.eq(choice[0]) & change.grid_lon.eq(choice[1])]
            st.caption("Fixed year comparison for the selected cell: 2024 versus 2025.")
            show = ["count_2024", "count_2025", "direction", "persistent_top10_both_years"]
            if "months_higher" in result:
                show.extend(["months_higher", "months_lower", "months_unchanged"])
            st.dataframe(result[show], hide_index=True)
with context:
    national = load_table("national_month", version)
    annual = national.groupby("year")[["collision_count", "severity_known", "recorded_ksi",
                                       "adjusted_ksi_known", "adjusted_ksi_sum"]].sum()
    st.line_chart(annual.collision_count)
    st.caption("National series for 1979–2025. Reporting practices and local authority codes changed over time.")
    st.download_button("Download national annual totals", annual.assign(snapshot_sha256=version).to_csv(),
                       "national_annual.csv", "text/csv")
    quality_stats = TABLES / "authority_ksi.csv"
    if quality_stats.is_file():
        intervals = load_table("authority_ksi", version)
        if authority != GB:
            intervals = intervals[intervals.authority.eq(authority)]
        st.subheader("Recorded severe or fatal collision proportions")
        st.caption("Wilson intervals for the fixed 2024–2025 reporting window.")
        st.dataframe(intervals[["authority", "severity_known", "ksi_share", "ci_low", "ci_high"]], hide_index=True)
    if (TABLES / "regional_month.csv").is_file() and (TABLES / "regional_yoy.csv").is_file():
        st.subheader("Matched-month regional change")
        st.caption("This comparison uses January–December 2024 and 2025. It describes reported collisions and does not adjust for traffic volume.")
        regions = load_table("regional_month", version)
        changes = load_table("regional_yoy", version)
        if authority == GB:
            scope_names = {"country": "Country", "urban_rural": "Urban and rural"}
            group = st.selectbox("Compare by", list(scope_names), format_func=scope_names.get)
            monthly_regions = regions[regions.scope.eq(group)]
            changes = changes[changes.scope.eq(group)]
        else:
            monthly_regions = regions[regions.scope.eq("authority") & regions.region.eq(authority)]
            changes = changes[changes.scope.eq("authority") & changes.region.eq(authority)]
        by_year = monthly_regions.assign(year=monthly_regions.year.astype(str))
        st.plotly_chart(px.line(by_year, x="month", y="collision_count", color="year", facet_col="region",
                                facet_col_wrap=3, markers=True, labels={"collision_count": "Reported collisions"}),
                        use_container_width=True)
        st.dataframe(changes[["region", "count_2024", "count_2025", "relative_change", "quarters_higher",
                              "quarters_lower", "direction"]], hide_index=True)
        st.download_button("Download regional comparison", changes.to_csv(index=False), "regional_yoy.csv", "text/csv")
with prediction:
    compare = OUTPUT / "models" / "model_comparison.csv"
    projections = list((OUTPUT / "models").glob("projection_*.csv"))
    if not compare.is_file() or len(projections) != 1:
        st.info("Forecast results become available after backtesting.")
    else:
        forecast = pd.read_csv(projections[0])
        if set(forecast.snapshot_sha256) != {version}:
            st.error("Forecast release does not match the selected dataset.")
        else:
            st.caption("Great Britain grid backtest on the finalized release. The historical dashboard filters do not change the model.")
            st.dataframe(pd.read_csv(compare), hide_index=True)
            errors = OUTPUT / "models" / "error_breakdown.csv"
            if errors.is_file():
                breakdown = pd.read_csv(errors)
                if set(breakdown.snapshot_sha256) != {version}:
                    raise ValueError("Forecast comparison and dashboard use different snapshots")
                protocol = json.loads((OUTPUT / "models" / "protocol.json").read_text(encoding="utf-8"))
                breakdown = breakdown[breakdown.phase.eq("test") & breakdown.model.eq(protocol["selected_on_validation_mae"])]
                st.caption("2025 errors for the method selected on 2024 data. Each cell is assigned to the nation with the most 2021–2023 collisions in that cell.")
                st.dataframe(breakdown[["group_type", "group", "grid_months", "mae", "zero_baseline_mae",
                                        "mean_error"]], hide_index=True)
            target, = forecast.target_month.unique()
            cutoff, = forecast.forecast_data_cutoff.unique()
            st.caption(f"Projection for {target} using finalized counts through {cutoff}. The final observed outcome is unavailable in this release.")
            st.dataframe(forecast.nlargest(10, "predicted")[[*GRID, "predicted", "model"]], hide_index=True)
