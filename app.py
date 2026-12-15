"""Explore GB STATS19 historical and recent collisions."""

import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
sys.path.insert(0, str(Path(__file__).resolve().parent))
from src.dashboard_data import projected_hotspots, select, severity_summary
from src.authority_names import load_authority_names, load_authority_notes, authority_label, matching_authorities, historical_links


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
    return select(data, start, end, authority)


@st.cache_data
def read_details(path, version):
    data = pd.read_parquet(path)
    if set(data.snapshot_sha256) != {version}:
        raise ValueError(f"Snapshot mismatch in {path.name}")
    return data


def download_selection(label, frame, filename):
    export = frame.assign(authority_filter=authority, authority_name=authority_names.get(authority, authority),
                          start_date=start, end_date=end, snapshot_sha256=version)
    st.download_button(label, export.to_csv(index=False), filename, "text/csv")


SEVERITY_GROUPS = {"authority": "Local authority", "weekday": "Weekday", "hour": "Hour", "road_type_label": "Road type"}


def severity_display(summary, dimension, names):
    groups = summary[dimension]
    if dimension == "authority":
        labels = groups.map(lambda code: names.get(code, code))
        groups = labels.where(~labels.duplicated(keep=False), labels + " (" + groups + ")")
    elif dimension == "weekday":
        groups = groups.map(dict(enumerate(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], 1)))
    elif dimension == "hour":
        groups = groups.map(lambda hour: f"{int(hour):02d}:00" if pd.notna(hour) else "Unknown")
    return pd.DataFrame({
        SEVERITY_GROUPS[dimension]: groups.astype("string").fillna("Unknown"),
        "Total collisions": summary.collision_count,
        "Serious or fatal": summary.recorded_ksi,
        "Serious or fatal share": 100 * summary.ksi_share,
        "95% confidence interval": [
            f"{low:.1%}–{high:.1%}" if pd.notna(low) and pd.notna(high) else "—"
            for low, high in zip(summary.ci_low, summary.ci_high)
        ],
    })


def select_forecast_point(map_key, choice_key):
    points = st.session_state[map_key].selection.points
    if points:
        st.session_state[choice_key] = int(points[-1]["customdata"][0])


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
source_state = PROJECT / "data" / "releases" / "source_state.json"
if source_state.is_file():
    update_state = json.loads(source_state.read_text(encoding="utf-8"))
    st.caption(f"Source check {update_state.get('last_checked_at', 'unavailable')} · Status {update_state.get('status', 'unavailable')} · Last successful download {update_state.get('last_successful_fetch_at', 'unavailable')}")
st.markdown("Counts describe police-reported injury collisions on public roads.")
minimum, maximum = daily.collision_date.min().date(), daily.collision_date.max().date()
authority_names = load_authority_names(TABLES)
authority_notes = load_authority_notes()
all_history = load_table("road_context_year_decoded", version)
first_year, last_year = int(all_history.year.min()), int(all_history.year.max())
links = historical_links(all_history, authority_names)
include_former = st.sidebar.checkbox("Include historical codes", key="former_codes",
                                     help="Also list former authorities with no recent records.")
available = all_history.authority.unique() if include_former else daily.authority.unique()
place_query = st.sidebar.text_input("Find a place or code", placeholder="e.g. Westminster or E06000001", key="authority_search")
matches = matching_authorities(available, authority_names, place_query)
authority_options = [GB, *matches]
current_authority = st.session_state.get("authority", GB)
if current_authority in set(available) and current_authority not in authority_options:
    authority_options.insert(1, current_authority)
authority = st.sidebar.selectbox("Local authority", authority_options,
                                  index=authority_options.index(current_authority) if current_authority in authority_options else 0,
                                  format_func=lambda code: authority_label(code, authority_names), key="authority")
if place_query:
    st.sidebar.caption(f"{len(matches)} matching areas. Select an area above to apply. Your current selection remains available.")
st.sidebar.caption(f"Selected: {authority_label(authority, authority_names)}")
if authority in authority_notes:
    st.sidebar.info(authority_notes[authority])
st.sidebar.subheader("Historical comparisons")
year_start, year_end = st.sidebar.slider("Historical years", first_year, last_year,
                                          (first_year, last_year), key="historical_years")
st.sidebar.caption("Annual totals and road comparisons only.")
st.sidebar.subheader("Recent analysis")
dates = st.sidebar.date_input("Collision dates", (minimum, maximum), min_value=minimum, max_value=maximum,
                              key="date_range")
st.sidebar.caption("Trends, hotspots, road conditions and severity.")
online_basemap = st.sidebar.checkbox("Use online basemap", value=True, key="online_basemap")
start, end = dates if len(dates) == 2 else (minimum, maximum)
scope = filtered(daily, start, end, authority)
geo = filtered(spatial, start, end, authority)
total = int(scope.collision_count.sum())
known = int(scope.severity_known.sum())
mapped = int(geo.collision_count.sum())
if mapped != int(scope.valid_geo.sum()):
    raise ValueError("Filtered map and total disagree on coordinate coverage")
history, map_tab, conditions_tab, context, statistics_tab, prediction = st.tabs(
    ["Recent trend", "Hotspots", "Road conditions and users", "Historical comparisons", "Statistics", "Forecast evaluation"])
area = authority_names.get(authority, authority)
recent_ready = len(dates) == 2 and not scope.empty
for panel in (history, map_tab, conditions_tab, statistics_tab, prediction):
    with panel:
        if len(dates) != 2:
            st.info("Select both a start date and an end date.")
        elif scope.empty:
            st.info("No recent records for this selection. Try Historical comparisons or change the filters.")
        else:
            if panel is not prediction:
                st.caption(f"{area} · {start} to {end} · {known:,} collisions with known severity")
            a, b, c = st.columns(3)
            a.metric("Reported collisions", f"{total:,}")
            b.metric("Serious or fatal share", f"{scope.recorded_ksi.sum() / known:.1%}" if known else "Unavailable")
            c.metric("Mapped collisions", f"{mapped:,} / {total:,}")
            if panel is prediction:
                st.caption(f"Recorded severity denominator: {known:,} collisions with known severity.")

detail_path = TABLES / "dashboard_collisions.parquet"
if recent_ready:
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
        if (TABLES / "dashboard_collisions.parquet").is_file():
            selected_details = filtered(read_details(TABLES / "dashboard_collisions.parquet", version), start, end, authority)
            if len(selected_details) != total:
                raise ValueError("Dashboard collision details do not match filtered totals")
            st.subheader("Recorded severity over time")
            month_detail = selected_details.assign(month=pd.to_datetime(selected_details.collision_date).dt.strftime("%Y-%m"))
            severity = severity_summary(month_detail, "month")
            st.line_chart(severity.set_index("month")[["ksi_share", "adjusted_ksi_share"]])
            st.caption("Recorded severe/fatal shares use collisions with known severity. Adjusted shares use the eligible covered denominator.")
            download_selection("Download monthly severity", severity, "monthly_severity.csv")
    with map_tab:
        cells = geo.groupby(GRID, as_index=False).collision_count.sum()
        if not cells.empty:
            st.subheader("Collision concentration")
            concentration = cells.assign(latitude=(cells.grid_lat + .5) * .01, longitude=(cells.grid_lon + .5) * .015)
            if online_basemap:
                density = px.density_map(concentration, lat="latitude", lon="longitude", z="collision_count",
                                         radius=12, zoom=5 if authority == GB else 9, height=400,
                                         map_style="open-street-map", color_continuous_scale="Viridis")
            else:
                density = px.density_heatmap(concentration, x="longitude", y="latitude", z="collision_count",
                                             histfunc="sum", nbinsx=60, nbinsy=60, color_continuous_scale="Viridis")
            st.plotly_chart(density, use_container_width=True)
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
                if "coverage_status" in result:
                    show.extend(["coverage_status", "observed_authority_months"])
                st.dataframe(result[show], hide_index=True)
    with conditions_tab:
        if not detail_path.is_file():
            st.info("Run analysis.py to prepare the road-condition and road-user details.")
        else:
            details = filtered(read_details(detail_path, version), start, end, authority)
            field = st.selectbox("Road condition", ["weather_conditions_label", "light_conditions_label", "road_surface_conditions_label"],
                                 format_func=lambda name: name.removesuffix("_label").replace("_", " ").title())
            conditions = severity_summary(details, field).sort_values("collision_count", ascending=False)
            st.plotly_chart(px.bar(conditions, x=field, y="collision_count"), use_container_width=True)
            st.dataframe(conditions, hide_index=True)
            st.caption("Categories include missing and unmapped values. The tables describe reported collisions under each condition.")
            download_selection("Download road conditions", conditions, "road_conditions.csv")
            for kind in ("casualty", "vehicle"):
                path = TABLES / f"dashboard_{kind}.parquet"
                if not path.is_file():
                    st.info(f"Prepare the supplementary {kind} records with analysis.py.")
                    continue
                supplement = filtered(read_details(path, version), start, end, authority)
                users = supplement.groupby("category_label").agg(records=("collision_id", "size"),
                                                                  distinct_collisions=("collision_id", "nunique")).reset_index()
                if kind == "vehicle":
                    unique = supplement.drop_duplicates(["collision_id", "category_label"])
                    severe = unique.groupby("category_label").ksi.agg(severity_known="count", recorded_ksi="sum").reset_index()
                    users = users.merge(severe, on="category_label", validate="one_to_one")
                    users["recorded_ksi_share"] = users.recorded_ksi / users.severity_known.where(users.severity_known.gt(0))
                    st.caption("An accident involving several vehicle categories appears once in each category. The categories overlap.")
                else:
                    fatalities = supplement.assign(fatal=supplement.casualty_severity.astype("string").eq("1").astype(int))
                    users = users.merge(fatalities.groupby("category_label").fatal.sum().rename("fatal_casualties"),
                                        on="category_label", how="left", validate="one_to_one")
                    st.caption("Casualty records count injured or killed people, including pedestrians and cyclists.")
                st.subheader(f"{kind.title()} categories")
                st.dataframe(users.sort_values("records", ascending=False), hide_index=True)
                download_selection(f"Download {kind} categories", users, f"{kind}_categories.csv")
with context:
    link = links.get(authority)
    years = all_history.year.between(year_start, year_end)
    period = all_history.loc[years]
    codes = [authority, link["legacy"]] if link else [authority]
    historical = period if authority == GB else period[period.authority.isin(codes)]
    annual_fields = ["collision_count", "severity_known", "recorded_ksi", "adjusted_ksi_known", "adjusted_ksi_sum"]
    annual = historical.groupby("year")[annual_fields].sum()
    st.caption(f"{area} · {year_start}–{year_end} · Annual reported injury collisions")
    if annual.empty:
        st.info("No records for these historical years. Try a different range or include historical codes.")
    else:
        peak = int(annual.collision_count.idxmax())
        a, b, c = st.columns(3)
        a.metric("Historical collisions", f"{annual.collision_count.sum():,}")
        b.metric("Years with records", str(len(annual)))
        c.metric("Peak year", str(peak), help=f"{annual.at[peak, 'collision_count']:,} collisions. Earliest year in a tie.")
        if link and year_start < link["from_year"]:
            st.caption(f"Same-name series · {link['legacy']} through {link['from_year'] - 1}, "
                       f"{authority} from {link['from_year']}. Historical boundaries may differ.")
        if len(annual) < year_end - year_start + 1:
            st.caption("Only years with observations count toward the total. Gaps indicate missing coverage.")
        compare_gb = authority != GB and st.checkbox("Compare with Great Britain (first observed year = 100)",
                                                      key="history_compare")
        timeline = annual.collision_count.rename(area).to_frame()
        if compare_gb:
            timeline[GB] = period.groupby("year").collision_count.sum()
            timeline = 100 * timeline / timeline.iloc[0]
        timeline = timeline.reindex(range(year_start, year_end + 1))
        fig = px.line(timeline, x=timeline.index, y=list(timeline.columns), markers=True,
                      labels={"value": "Index" if compare_gb else "Collisions", "variable": "Area", "x": "Year"})
        fig.update_xaxes(tickformat="d", title="Year", dtick=1 if year_end - year_start < 12 else None)
        if year_start == year_end:
            fig.update_xaxes(range=[year_start - 0.5, year_end + 0.5])
        fig.update_traces(connectgaps=False)
        st.plotly_chart(fig, use_container_width=True, key="annual_chart")
        export_info = dict(authority_filter=authority, area=area, start_year=year_start, end_year=year_end,
                           snapshot_sha256=version)
        annual_export = annual.assign(**export_info)
        if compare_gb:
            annual_export["area_index"] = timeline[area]
            annual_export["national_index"] = timeline[GB]
        st.download_button("Download annual totals", annual_export.to_csv(), "annual_totals.csv", "text/csv")
        st.subheader("Historical road comparisons")
        category = st.selectbox("Historical grouping", ["road_type_label", "urban_or_rural_area_label"],
                                format_func=lambda name: name.removesuffix("_label").replace("_", " ").title())
        history_groups = historical.groupby(["year", category], as_index=False)[annual_fields[:3]].sum()
        st.plotly_chart(px.line(history_groups, x="year", y="collision_count", color=category, markers=True),
                        use_container_width=True)
        st.caption("Road classifications and reporting practices changed over time. Missing categories are retained.")
        st.download_button("Download historical road comparison", history_groups.assign(**export_info).to_csv(index=False),
                           "historical_road_comparison.csv", "text/csv")
    show_two_years = year_start <= 2024 and year_end >= 2025 and authority in set(daily.authority)
    quality_stats = TABLES / "authority_ksi.csv"
    if show_two_years and quality_stats.is_file():
        intervals = load_table("authority_ksi", version)
        if authority != GB:
            intervals = intervals[intervals.authority.eq(authority)]
        st.subheader("Recorded severe or fatal collision proportions")
        st.caption("Wilson intervals for the fixed 2024–2025 reporting window.")
        st.dataframe(intervals[["authority", "severity_known", "ksi_share", "ci_low", "ci_high"]], hide_index=True)
    if show_two_years and (TABLES / "regional_month.csv").is_file() and (TABLES / "regional_yoy.csv").is_file():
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
with statistics_tab:
    st.subheader("Great Britain · association between area and severity")
    association = TABLES / "analysis_quality.json"
    if association.is_file():
        values = json.loads(association.read_text(encoding="utf-8"))
        excluded = int(daily.collision_count.sum()) - values["total"]
        st.caption(f"Fixed 2024–2025 national sample · At least 100 known outcomes per authority · {excluded:,} collisions excluded")
        st.dataframe(pd.DataFrame([{
            "Local authorities": values["authorities"],
            "Collisions analyzed": values["total"],
            "Cramér’s V": round(values["cramers_v"], 3),
        }]), hide_index=True, use_container_width=True)
    if recent_ready and detail_path.is_file():
        details = filtered(read_details(detail_path, version), start, end, authority)
        st.subheader(f"{area} · recorded severity")
        dimension = st.selectbox("Compare serious or fatal share by", list(SEVERITY_GROUPS),
                                 format_func=SEVERITY_GROUPS.get, key="severity_dimension")
        severity = severity_summary(details, dimension)
        st.dataframe(severity_display(severity, dimension, authority_names), hide_index=True, use_container_width=True,
                     column_config={"Serious or fatal share": st.column_config.NumberColumn(format="%.1f%%")})
        st.caption(f"Shares and Wilson intervals use {known:,} collisions with known severity · {total - known:,} excluded")
        download_selection("Download severity intervals", severity, "severity_intervals.csv")
    trend_path = TABLES / "regional_trend_statistics.csv"
    if trend_path.is_file() and authority in set(daily.authority):
        trend = load_table("regional_trend_statistics", version)
        trend = trend[trend.scope.eq("national")] if authority == GB else trend[trend.scope.eq("authority") & trend.region.eq(authority)]
        st.subheader(f"{area} · calendar-month adjusted change")
        st.caption("Fixed January 2024–December 2025 window. Poisson counts include calendar-month effects and calendar-day exposure. Pearson dispersion inflates uncertainty when greater than one. q_value uses BH correction and q_value_by gives the dependence-conservative BY sensitivity within each scope family.")
        st.dataframe(trend.drop(columns="snapshot_sha256"), hide_index=True)
        st.caption("Twenty-four monthly observations provide limited trend evidence. Recording changes, residual time dependence and boundary changes remain relevant.")
        st.download_button("Download adjusted change", trend.to_csv(index=False), "regional_trend_statistics.csv", "text/csv")
with prediction:
    compare = OUTPUT / "models" / "model_comparison.csv"
    projections = list((OUTPUT / "models").glob("projection_*.csv"))
    if not compare.is_file() or len(projections) != 1:
        st.info("Forecast results become available after backtesting.")
    else:
        forecast = read_table(projections[0], version, ())
        if not forecast.empty:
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
            top = projected_hotspots(forecast)
            st.subheader("Projected Top 10")
            options = dict(color="predicted", hover_data=GRID, custom_data=["rank"],
                           hover_name="rank", color_continuous_scale="Viridis",
                           labels={"predicted": "Projected collisions", "rank": "Rank"})
            if online_basemap:
                forecast_map = px.scatter_map(top, lat="latitude", lon="longitude", zoom=5,
                                              map_style="open-street-map", **options)
            else:
                forecast_map = px.scatter(top, x="longitude", y="latitude", **options)
            forecast_map.update_traces(marker={"size": 12})
            map_key = f"forecast_map_{version}_{target}_{online_basemap}"
            choice_key = f"forecast_rank_{version}_{target}"
            st.plotly_chart(forecast_map, use_container_width=True, key=map_key,
                            selection_mode="points", on_select=lambda: select_forecast_point(map_key, choice_key))
            labels = top.set_index("rank").apply(lambda row: f"{int(row.grid_lat)}, {int(row.grid_lon)}", axis=1)
            selected_rank = st.selectbox("Projected hotspot", top["rank"].tolist(), key=choice_key,
                                         format_func=lambda rank: f"#{rank} · Grid {labels[rank]}")
            chosen = top.loc[top["rank"].eq(selected_rank)].iloc[0]
            st.write(f"Rank {selected_rank} · {chosen.predicted:.2f} projected collisions in {target}")
            cell = spatial[spatial.grid_lat.eq(chosen.grid_lat) & spatial.grid_lon.eq(chosen.grid_lon)]
            months = pd.date_range(minimum.replace(day=1), maximum.replace(day=1), freq="MS")
            history = cell.set_index("collision_date").collision_count.resample("MS").sum().reindex(months, fill_value=0)
            st.caption("Observed monthly collisions in this grid across all authorities in the 2024–2025 reporting window.")
            st.line_chart(history.rename("Observed collisions"))
            st.dataframe(top[["rank", *GRID, "predicted", "model"]], hide_index=True)
            st.download_button("Download projected Top 10", top.to_csv(index=False), "projection_top10.csv", "text/csv")
