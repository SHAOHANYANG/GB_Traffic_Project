"""Explore the 2024–2025 GB STATS19 reporting window."""

import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
sys.path.insert(0, str(Path(__file__).resolve().parent))
from src.dashboard_data import projected_hotspots, select, severity_summary
from src.authority_names import load_authority_names, load_authority_notes, authority_label, matching_authorities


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
PERCENT = "Serious or fatal (%)"
INTERVAL = "95% confidence interval"
INTERVAL_NOTE = ("The 95% confidence interval shows a plausible range for the underlying percentage. "
                 "A narrower range means a more precise estimate.")
LIMITS = {"insufficient_counts": "Under 100 collisions in a year",
          "incomplete_authority_period": "Missing months"}


def show_percentages(frame):
    config = {PERCENT: st.column_config.NumberColumn(format="%.1f%%")}
    if INTERVAL in frame:
        config.update({
            "Total collisions": st.column_config.NumberColumn("Collisions", help="All reported collisions in this group."),
            "Serious or fatal": st.column_config.NumberColumn("KSI count", help="Collisions with at least one death or serious injury."),
            PERCENT: st.column_config.NumberColumn("KSI (%)", format="%.1f%%",
                help="Percentage of collisions with known severity that were serious or fatal."),
            INTERVAL: st.column_config.TextColumn("95% range", help=INTERVAL_NOTE),
        })
    st.dataframe(frame, hide_index=True, use_container_width=True, column_config=config)


def monthly_chart(counts):
    st.line_chart(counts.rename_axis("Month").rename("Collisions"), x_label="Month", y_label="Reported collisions")


def area_name(code):
    return authority_names.get(code, code)


def adjusted_display(trend):
    rows = []
    for row in trend.itertuples():
        estimated = row.status == "estimated"
        rows.append({
            "Area": area_name(row.region),
            "2024 collisions": row.count_2024,
            "2025 collisions": row.count_2025,
            "Daily change (%)": f"{row.rate_ratio - 1:+.1%}" if estimated else "—",
            INTERVAL: f"{row.ci_low - 1:+.1%} to {row.ci_high - 1:+.1%}" if estimated else LIMITS[row.status],
        })
    return pd.DataFrame(rows)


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
        PERCENT: 100 * summary.ksi_share,
        INTERVAL: [
            f"{low:.1%}–{high:.1%}" if pd.notna(low) and pd.notna(high) else "—"
            for low, high in zip(summary.ci_low, summary.ci_high)
        ],
    })


def select_forecast_point(map_key, choice_key):
    points = st.session_state[map_key].selection.points
    if points:
        st.session_state[choice_key] = int(points[-1]["customdata"][0])


st.set_page_config(page_title="Great Britain Road Collisions", layout="wide")
st.html("""
<style>
@media (max-width: 1150px) {
    [data-baseweb="tab-list"] { flex-wrap: wrap; row-gap: 0; }
    [data-baseweb="tab-highlight"] { display: none; }
    [data-baseweb="tab"][aria-selected="true"] { box-shadow: inset 0 -2px currentColor; }
}
</style>
""")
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
st.caption(f"Source · UK Department for Transport (STATS19) · Final data through {quality['max_date']}")
source_state = PROJECT / "data" / "releases" / "source_state.json"
if source_state.is_file():
    update_state = json.loads(source_state.read_text(encoding="utf-8"))
    with st.expander("Data version and update history"):
        st.caption(f"Data version {version[:12]} · Last checked {update_state.get('last_checked_at', 'unavailable')} · Status {update_state.get('status', 'unavailable')} · Last successful download {update_state.get('last_successful_fetch_at', 'unavailable')}")
st.markdown("We count police-reported collisions on public roads where someone was injured or killed. Each collision counts once.")
minimum, maximum = daily.collision_date.min().date(), daily.collision_date.max().date()
authority_names = load_authority_names(TABLES)
authority_notes = load_authority_notes()
place_query = st.sidebar.text_input("Find a place or code", placeholder="e.g. Westminster or E06000001", key="authority_search")
matches = matching_authorities(daily.authority.unique(), authority_names, place_query)
authority_options = [GB, *matches]
current_authority = st.session_state.get("authority", GB)
if current_authority in set(daily.authority) and current_authority not in authority_options:
    authority_options.insert(1, current_authority)
authority = st.sidebar.selectbox("Local authority", authority_options,
                                  index=authority_options.index(current_authority) if current_authority in authority_options else 0,
                                  format_func=lambda code: authority_label(code, authority_names), key="authority")
if place_query:
    st.sidebar.caption(f"{len(matches)} matching areas. Select an area above to apply. Your current selection remains available.")
st.sidebar.caption(f"Selected: {authority_label(authority, authority_names)}")
if authority in authority_notes:
    st.sidebar.info(authority_notes[authority])
dates = st.sidebar.date_input("Collision dates", (minimum, maximum), min_value=minimum, max_value=maximum,
                              key="date_range")
online_basemap = st.sidebar.checkbox("Show streets on hotspot maps", value=True, key="online_basemap",
                                     help="Requires internet access. Turn off to plot locations by latitude and longitude.")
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
st.caption(f"Selected area and dates · {area_name(authority)} · {start} to {end}")
a, b, c = st.columns(3)
a.metric("Reported collisions", f"{total:,}")
b.metric(PERCENT, f"{scope.recorded_ksi.sum() / known:.1%}" if known else "Unavailable")
c.metric("Valid records", f"{mapped:,}", help="Collisions with usable location coordinates.")
st.caption(f"**Serious or fatal (%)** · Of {known:,} collisions with known severity, "
           f"{int(scope.recorded_ksi.sum()):,} involved a serious injury or death.  \n"
           f"**Valid records** · {mapped:,} of {total:,} collisions have usable coordinates for hotspot analysis.")
history, map_tab, conditions_tab, context, statistics_tab, prediction = st.tabs(
    ["Recent trend", "Hotspots", "Road conditions and users", "Historical comparisons", "Statistics", "Forecast evaluation"])
with history:
    monthly = scope.assign(month=scope.collision_date.dt.to_period("M").dt.to_timestamp())
    st.subheader("How many collisions were reported each month?")
    st.caption("Each point counts collisions in the selected area. The first and last months include only the dates selected.")
    monthly_chart(monthly.groupby("month").collision_count.sum())
    left, right = st.columns(2)
    left.metric("People injured or killed", f"{int(scope.casualties.sum()):,}")
    right.metric("Collisions with at least one death", f"{int(scope.fatal_count.sum()):,}")
    missing_casualties = total - int(scope.casualty_count_known.sum())
    st.caption("One collision can injure or kill several people. A collision with multiple deaths still counts once on the right.")
    if missing_casualties:
        st.caption(f"Reports for {missing_casualties:,} collisions did not specify how many people were hurt or killed.")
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
            st.subheader("When do collisions happen most often?")
            st.caption("Yellow means more collisions and purple means fewer. Monday at 08:00 includes all Mondays from 08:00 to 08:59 in the selection.")
            heat = px.imshow(weekday_hour, aspect="auto", color_continuous_scale="Viridis",
                             labels=dict(x="Hour of day (24-hour clock)", y="Day of week", color="Collisions"))
            heat.update_traces(hovertemplate="%{y} · %{x:02d}:00–%{x:02d}:59<br>%{z:,} collisions<extra></extra>")
            st.plotly_chart(heat, use_container_width=True)
        if len(timed) < len(hourly):
            st.caption(f"Excluded {total - int(timed.collision_count.sum()):,} collisions with missing day or hour.")
    st.download_button("Download filtered daily totals", scope.to_csv(index=False), "collision_totals.csv", "text/csv")
    if (TABLES / "dashboard_collisions.parquet").is_file():
        selected_details = filtered(read_details(TABLES / "dashboard_collisions.parquet", version), start, end, authority)
        if len(selected_details) != total:
            raise ValueError("Dashboard collision details do not match filtered totals")
        st.subheader("Killed or Seriously Injured (KSI) by month")
        st.write("A KSI collision is one in which at least one person was killed or seriously injured. "
                 "Both lines show a percentage of collisions each month.")
        month_detail = selected_details.assign(month=pd.to_datetime(selected_details.collision_date).dt.strftime("%Y-%m"))
        severity = severity_summary(month_detail, "month")
        share_labels = {"adjusted_ksi_share": "Adjusted estimate", "ksi_share": "Police records"}
        shares = severity.set_index("month")[list(share_labels)].rename(columns=share_labels)
        st.line_chart((100 * shares).rename_axis("Month"), color=["#0068C9", "#73B9FF"], x_label="Month", y_label=PERCENT)
        st.caption("**Light blue · Police records**  \n"
                   "The percentage of collisions police recorded as serious or fatal each month, "
                   "using only collisions with known severity.")
        st.caption("**Dark blue · Adjusted estimate**  \n"
                   "To account for differences in police reporting, we count each fatal collision as 1 and use the "
                   "Department for Transport’s probability of serious injury for each nonfatal collision. "
                   "The line shows the monthly average of the available values.")
        download_selection("Download monthly severity", severity, "monthly_severity.csv")
with map_tab:
    cells = geo.groupby(GRID, as_index=False).collision_count.sum()
    if not cells.empty:
        st.subheader("Where are collisions concentrated?")
        st.caption("Yellow marks areas with more reported collisions and purple marks areas with fewer. "
                   "We group nearby reports into grid cells, so the dots line up at cell centres. "
                   "Busy roads may have more collisions simply because more people travel there.")
        map_labels = {"latitude": "Latitude", "longitude": "Longitude", "collision_count": "Collisions", "rank": "Rank"}
        concentration = cells.assign(latitude=(cells.grid_lat + .5) * .01, longitude=(cells.grid_lon + .5) * .015)
        if online_basemap:
            density = px.density_map(concentration, lat="latitude", lon="longitude", z="collision_count",
                                     radius=12, labels=map_labels, zoom=5 if authority == GB else 9, height=400,
                                     map_style="open-street-map", color_continuous_scale="Viridis")
        else:
            density = px.density_heatmap(concentration, x="longitude", y="latitude", z="collision_count",
                                         histfunc="sum", labels=map_labels, nbinsx=60, nbinsy=60, color_continuous_scale="Viridis")
            density.update_coloraxes(colorbar_title_text="Collisions")
        st.plotly_chart(density, use_container_width=True)
    top = cells.sort_values(["collision_count", *GRID], ascending=[False, True, True]).head(10).copy()
    if top.empty:
        st.info("No collisions with usable coordinates in this selection.")
    else:
        top["latitude"] = (top.grid_lat + .5) * .01
        top["longitude"] = (top.grid_lon + .5) * .015
        top["rank"] = range(1, len(top) + 1)
        st.subheader("Top 10 grid cells by collision count")
        st.caption("Each circle marks one grid cell. Larger circles mean more collisions during the selected dates. "
                   "Hover over a circle to see its rank and count.")
        chart_options = dict(size="collision_count", color="collision_count", labels=map_labels, hover_data=["rank"],
                             height=475, color_continuous_scale="Viridis")
        if online_basemap:
            chart = px.scatter_map(top, lat="latitude", lon="longitude", zoom=5 if authority == GB else 9,
                                   map_style="open-street-map", **chart_options)
        else:
            chart = px.scatter(top, x="longitude", y="latitude", **chart_options)
            st.caption("Hotspot grid centres shown by longitude and latitude.")
        st.plotly_chart(chart, use_container_width=True)
        st.caption("Rank 1 has the most collisions. Grid row and column are location IDs. "
                   "One row spans 0.01° of latitude and one column spans 0.015° of longitude.")
        st.dataframe(top[["rank", *GRID, "collision_count"]].rename(columns={
            **map_labels, "grid_lat": "Grid row", "grid_lon": "Grid column"}), hide_index=True, use_container_width=True)
        st.subheader("Monthly collisions in one hotspot")
        choices = {(r.grid_lat, r.grid_lon): f"Rank {r.rank} · Row {r.grid_lat}, column {r.grid_lon} · {r.collision_count:,} collisions"
                   for r in top.itertuples()}
        choice = st.selectbox("Choose a grid cell from the ranking", list(choices), format_func=choices.get)
        cell = geo[geo.grid_lat.eq(choice[0]) & geo.grid_lon.eq(choice[1])]
        series = cell.groupby("collision_date").collision_count.sum().reindex(pd.date_range(start, end), fill_value=0)
        st.caption("Each point shows the number of collisions in this cell for one month within your selected dates.")
        monthly_chart(series.resample("MS").sum())
        change_path = TABLES / "hotspot_changes.csv"
        if change_path.is_file():
            change = load_table("hotspot_changes", version)
            result = change[change.scope.eq(authority) & change.grid_lat.eq(choice[0]) & change.grid_lon.eq(choice[1])]
            if result.empty or result.iloc[0].get("coverage_status") != "present_in_final_release":
                st.caption("A full-year comparison is unavailable because some months are missing.")
            else:
                row = result.iloc[0]
                ranking = ("This cell ranked in the top 10 in both years." if row.persistent_top10_both_years
                           else "This cell fell outside the top 10 in at least one year.")
                st.write(f"Full-year collision counts · **{row.count_2024:,} in 2024** and **{row.count_2025:,} in 2025**. {ranking}")
        top = top.assign(authority=authority, start=start, end=end, snapshot_sha256=version)
        st.download_button("Download this Top 10", top.to_csv(index=False), "hotspots.csv", "text/csv")
with conditions_tab:
    detail_path = TABLES / "dashboard_collisions.parquet"
    if not detail_path.is_file():
        st.info("Run analysis.py to prepare the road-condition and road-user details.")
    else:
        details = filtered(read_details(detail_path, version), start, end, authority)
        st.subheader("What were conditions like when collisions happened?")
        fields = {"weather_conditions_label": "Weather", "light_conditions_label": "Lighting",
                  "road_surface_conditions_label": "Road surface"}
        field = st.selectbox("Group collisions by", list(fields), format_func=fields.get)
        conditions = severity_summary(details, field).sort_values("collision_count", ascending=False)
        heading = fields[field]
        st.caption("Each bar counts all reported collisions in that category. We do not know how much people drove "
                   "in each condition, so a taller bar alone does not mean higher risk.")
        st.plotly_chart(px.bar(conditions, x=field, y="collision_count",
                               labels={field: heading, "collision_count": "Reported collisions"}), use_container_width=True)
        display = pd.DataFrame({
            heading: conditions[field],
            "Valid records": conditions.severity_known,
            "Serious or fatal": conditions.recorded_ksi,
            PERCENT: 100 * conditions.ksi_share,
        })
        st.markdown(f"**Serious or fatal collisions by {heading.lower()}**")
        st.caption("Here, valid records are collisions with known severity. For each row, divide the serious or fatal "
                   "count by the valid records to get the percentage.")
        show_percentages(display)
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
                st.subheader("Which vehicles were involved?")
                st.caption("Two cars in one crash count as two vehicles and one collision. A car and a bicycle count "
                           "in both rows. The percentage uses collisions with known severity for that vehicle type.")
                view = users.rename(columns={"category_label": "Vehicle type", "records": "Vehicles",
                                             "distinct_collisions": "Collisions", "recorded_ksi": "Serious or fatal"})
                view[PERCENT] = users.recorded_ksi_share * 100
                view = view.drop(columns=["severity_known", "recorded_ksi_share"])
            else:
                fatalities = supplement.assign(fatal=supplement.casualty_severity.astype("string").eq("1").astype(int))
                users = users.merge(fatalities.groupby("category_label").fatal.sum().rename("fatal_casualties"),
                                    on="category_label", how="left", validate="one_to_one")
                st.subheader("Who was injured or killed?")
                st.caption("Each person counts once. Deaths are included in the people total. "
                           "The last column counts separate collisions involving injured or killed people in each group.")
                view = users.rename(columns={"category_label": "Road user", "records": "People injured or killed",
                                             "fatal_casualties": "Deaths", "distinct_collisions": "Collisions"})
                view = view[["Road user", "People injured or killed", "Deaths", "Collisions"]]
            st.caption("Motorcycle engine size is in cubic centimetres (cc). Goods vehicle weight is the maximum "
                       "loaded weight (mgw) in tonnes (t). Unmapped means the data guide has no label for that code.")
            show_percentages(view.loc[users.sort_values("records", ascending=False).index])
            download_selection(f"Download {kind} categories", users, f"{kind}_categories.csv")
with context:
    national = load_table("national_month", version)
    annual = national.groupby("year")[["collision_count", "severity_known", "recorded_ksi",
                                       "adjusted_ksi_known", "adjusted_ksi_sum"]].sum()
    st.subheader("Great Britain · Annual collisions, 1979–2025")
    st.caption("Each point is the national total for one year. This chart always covers all of Great Britain. "
               "Use the next chart to explore a local area. Reporting practices changed over time.")
    st.line_chart(annual.collision_count.rename_axis("Year").rename("Collisions"),
                  x_label="Year", y_label="Reported collisions")
    st.download_button("Download national annual totals", annual.assign(snapshot_sha256=version).to_csv(),
                       "national_annual.csv", "text/csv")
    st.subheader("How did collision counts change on different roads?")
    st.caption("Choose an area and a way to group roads below. This chart uses all available years for that area code. "
               "Older codes are listed separately, so gaps can mean missing data or a code change.")
    historical = load_table("road_context_year_decoded", version)
    historical_options = [GB, *matching_authorities(historical.authority.unique(), authority_names)]
    historical_authority = st.selectbox("Area for this chart only", historical_options,
                                        index=historical_options.index(authority),
                                        format_func=lambda code: authority_label(code, authority_names))
    if historical_authority in authority_notes:
        st.info(authority_notes[historical_authority])
    if historical_authority != GB:
        historical = historical[historical.authority.eq(historical_authority)]
    group_labels = {"road_type_label": "Road type", "urban_or_rural_area_label": "Urban or rural area"}
    category = st.selectbox("Compare annual collisions by", list(group_labels), format_func=group_labels.get)
    history_groups = historical.groupby(["year", category], as_index=False)[["collision_count", "severity_known", "recorded_ksi"]].sum()
    if history_groups.empty:
        st.info("No historical observations exist for this reported authority code.")
    else:
        st.markdown(f"**{area_name(historical_authority)} · {history_groups.year.min()}–{history_groups.year.max()}**")
        st.caption("Each line shows one road category. Unknown or unallocated means the report lacked a usable category.")
        roads = px.line(history_groups, x="year", y="collision_count", color=category,
                        labels={"year": "Year", "collision_count": "Reported collisions", category: group_labels[category]})
        roads.update_xaxes(tickformat="d")
        st.plotly_chart(roads, use_container_width=True)
        st.download_button("Download historical road comparison", history_groups.assign(snapshot_sha256=version).to_csv(index=False),
                           "historical_road_comparison.csv", "text/csv")
    quality_stats = TABLES / "authority_ksi.csv"
    if quality_stats.is_file():
        intervals = load_table("authority_ksi", version)
        if authority != GB:
            intervals = intervals[intervals.authority.eq(authority)]
        st.subheader("Serious or fatal collisions by area · 2024–2025")
        st.caption(f"The tables below use the sidebar area ({area_name(authority)}) and both full years. "
                   "KSI means Killed or Seriously Injured. KSI count includes each serious or fatal collision once. "
                   "KSI (%) divides that count by collisions with known severity in the row. " + INTERVAL_NOTE)
        show_percentages(severity_display(intervals, "authority", authority_names))
    if (TABLES / "regional_month.csv").is_file() and (TABLES / "regional_yoy.csv").is_file():
        st.subheader("Monthly collisions in 2025 compared with 2024")
        st.caption(f"{area_name(authority)} · Compare the two lines at the same month. The higher line shows which year "
                   "had more reported collisions. Both full years are included regardless of the selected dates.")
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
        by_year = monthly_regions.assign(year=monthly_regions.year.astype(str), region=monthly_regions.region.map(area_name))
        comparison = px.line(by_year, x="month", y="collision_count", color="year", facet_col="region",
                             facet_col_wrap=3, markers=True, labels={"collision_count": "Reported collisions",
                             "month": "Month", "year": "Year", "region": "Area"})
        comparison.for_each_annotation(lambda a: a.update(text=a.text.split("=", 1)[-1]))
        comparison.update_xaxes(tickvals=[1, 4, 7, 10], ticktext=["Jan", "Apr", "Jul", "Oct"])
        st.plotly_chart(comparison, use_container_width=True)
        st.markdown("**Annual totals and changes by quarter**")
        st.caption("Change compares the 2025 total with 2024. Higher and lower count how many of the four "
                   "three-month periods had more or fewer collisions than the same period in 2024. Ties count in neither column.")
        patterns = {**LIMITS, "increase_in_at_least_three_quarters": "Up in 3 or 4 quarters",
                    "decrease_in_at_least_three_quarters": "Down in 3 or 4 quarters",
                    "mixed_or_unchanged": "Mixed or unchanged"}
        st.dataframe(pd.DataFrame({
            "Area": changes.region.map(area_name), "2024 collisions": changes.count_2024,
            "2025 collisions": changes.count_2025,
            "Change (%)": changes.relative_change.map(lambda value: f"{value:+.1%}" if pd.notna(value) else "—"),
            "Higher": changes.quarters_higher.astype("Int64"), "Lower": changes.quarters_lower.astype("Int64"),
            "Annual pattern": changes.direction.map(patterns),
        }), hide_index=True, use_container_width=True)
        st.download_button("Download regional comparison", changes.to_csv(index=False), "regional_yoy.csv", "text/csv")
with statistics_tab:
    association = TABLES / "analysis_quality.json"
    if association.is_file():
        values = json.loads(association.read_text(encoding="utf-8"))
        st.subheader("How closely is collision severity linked to location?")
        st.caption("Great Britain · Full years 2024 and 2025. Each local authority included here had at least 100 "
                   "collisions with known severity. Cramér’s V measures the strength of the link between area and "
                   "whether a collision was serious or fatal. It ranges from 0 (no link) to 1 (strongest link).")
        st.dataframe(pd.DataFrame([{
            "Local authorities": values["authorities"],
            "Collisions analyzed": values["total"],
            "Cramér’s V": round(values["cramers_v"], 3),
        }]), hide_index=True, use_container_width=True)
    detail_path = TABLES / "dashboard_collisions.parquet"
    if detail_path.is_file():
        details = filtered(read_details(detail_path, version), start, end, authority)
        st.subheader("What percentage of collisions were serious or fatal?")
        dimension = st.selectbox("Compare groups within the selected area and dates", list(SEVERITY_GROUPS),
                                 format_func=SEVERITY_GROUPS.get, key="severity_dimension")
        severity = severity_summary(details, dimension)
        st.caption("KSI means Killed or Seriously Injured. KSI count includes each serious or fatal collision once. "
                   f"KSI (%) divides that count by collisions with known severity in the row ({known:,} included overall, {total - known:,} excluded). "
                   + INTERVAL_NOTE)
        show_percentages(severity_display(severity, dimension, authority_names))
        download_selection("Download severity intervals", severity, "severity_intervals.csv")
    trend_path = TABLES / "regional_trend_statistics.csv"
    if trend_path.is_file():
        trend = load_table("regional_trend_statistics", version)
        trend = trend[trend.scope.eq("national")] if authority == GB else trend[trend.scope.eq("authority") & trend.region.eq(authority)]
        st.subheader("Did daily collision counts change from 2024 to 2025?")
        st.caption("The totals cover both full years. Daily change estimates how much higher (+) or lower (−) "
                   "the daily count was in 2025 after accounting for seasonal patterns and days per month. "
                   "Traffic volume is unknown.")
        st.dataframe(adjusted_display(trend), hide_index=True, use_container_width=True,
                     column_config={"2024 collisions": "2024 total", "2025 collisions": "2025 total",
                                    INTERVAL: st.column_config.TextColumn("95% range", help=INTERVAL_NOTE)})
        st.caption("If the 95% confidence interval includes 0%, the data do not show a clear increase or decrease. "
                   "The download includes the full statistical results.")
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
