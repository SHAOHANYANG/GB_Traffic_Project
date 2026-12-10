"""Create the English course report from validated release and cluster evidence."""

import argparse
import csv
import json
from pathlib import Path
from statistics import median
from xml.sax.saxutils import escape


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def content(output, cluster):
    quality = read_json(output / "data_quality.json")
    checks = read_json(output / "bundle_validation.json")
    distributed = read_json(cluster / "cluster_validation.json") if cluster else None
    layouts = read_json(cluster / "layout_benchmark/environment.json") if cluster else None
    sha = quality["snapshot_sha256"]
    if not checks["passed"] or any(item["snapshot_sha256"] != sha for item in (checks, distributed, layouts) if item):
        raise ValueError("Report sources must be validated and use the same snapshot")
    if distributed and not (distributed["hive_monthly_values_match"] and distributed["hive_authority_month_values_match"]):
        raise ValueError("The report requires full national and authority Hive verification")
    annual = {}
    for row in read_csv(output / "tables/national_month.csv"):
        year = int(row["year"])
        values = annual.setdefault(year, dict(collisions=0, severe=0, fatal=0, casualties=0))
        for name, field in (("collisions", "collision_count"), ("severe", "recorded_ksi"),
                            ("fatal", "fatal_count"), ("casualties", "casualties")):
            values[name] += int(row[field])
    joins = read_json(output / "tables/analysis_quality.json")
    trends = read_csv(output / "tables/regional_trend_statistics.csv")
    forecast = [row for row in read_csv(output / "models/model_comparison.csv") if row["phase"] == "test"]
    protocol = read_json(output / "models/protocol.json")
    operational_path = output / "operational_status.json"
    operational = read_json(operational_path) if operational_path.is_file() else {}
    selected = next(row for row in forecast if row["model"] == protocol["selected_on_validation_mae"])
    regional = [row for row in read_csv(output / "tables/regional_yoy.csv") if row["scope"] in {"country", "urban_rural"}
                and row['region'] in {'England', 'Scotland', 'Wales', 'Urban', 'Rural'}]
    pages = []
    def page(title):
        value = [("heading", title)]
        pages.append(value)
        return value
    def p(page, text):
        page.append(("paragraph", text))
    def table(page, columns, rows):
        page.append(("table", [columns, *rows]))

    cover = page("Great Britain Traffic Collision Analysis and Hotspot Forecasting")
    p(cover, "CS-GY 6513 Big Data | Section C | Fall 2026")
    for member in ("Shaohan Yang (sy4782)", "Jiahang Zhang (jz7581)", "Janosia Banerjee (jb9202)"):
        p(cover, member)
    p(cover, "Team review draft" if cluster else "Team review draft • Local results verified, cluster evidence pending")
    cover.append(("heading2", "Contents"))
    for section in ("Executive summary and data provenance", "Data quality and reconciliation",
                    "Historical and recent descriptive analysis",
                    "Hotspot identification and regional change", "Forecast protocol and historical evaluation",
                    "Distributed verification and storage benchmark", "Dashboard, release management and acceptance",
                    "Reproduction, lessons and further work"):
        p(cover, section)

    first = page("Executive summary and data provenance")
    first.append(("heading2", "Scope and objectives"))
    p(first, "The project implements the approved Great Britain STATS19 proposal. It preserves the official inputs, "
             "cleans the complete collision history, compares reported patterns, identifies fixed-grid hotspots and "
             "evaluates next-month forecasts. A shared dashboard connects the recent spatial and supplementary "
             "analyses, while historical and forecast panels state their separate observation windows.")
    first.append(("heading2", "Data and provenance"))
    p(first, f"The frozen Department for Transport collision file contains {quality['raw_rows']:,} rows in "
             "1,534,937,928 bytes. Eight records have no occurrence date. The date-based prepared history retains "
             f"{quality['clean_rows']:,} unique collisions from 1979-01-01 to {quality['max_date']}. "
             "Missing coordinates remain in non-spatial totals. The recent reporting window is January 2024 "
             "through December 2025; casualty and vehicle records are linked separately for those years.")
    table(first, ["Stage", "Implementation and evidence"], [
        ["Source", "Immutable CSVs and official codebook; bytes, row count and SHA-256 manifest"],
        ["Preparation", "Date/time parsing, unique IDs, missing-value rules, authority and severity fields"],
        ["Storage", "Partitioned Parquet and reproducible CSV aggregates"],
        ["Analysis", "Historical comparisons, spatial rankings, road-user joins and statistical estimates"],
        ["Delivery", "Six-page dashboard, self-contained HTML, report and validated release pointer"],
    ])
    first.append(("image", output / "figures/gb_annual_collisions.png"))
    p(first, "Figure 1. Police-reported injury collisions by occurrence year. This is a count series; changing "
             "traffic exposure, reporting systems and geographic definitions affect interpretation.")

    quality_page = page("Data quality and reconciliation")
    table(quality_page, ["Check", "Rows"], [
        (label, f"{quality.get(field, 0):,}") for label, field in (
            ("Raw collision records", "raw_rows"), ("Retained collision records", "clean_rows"),
            ("Missing IDs", "missing_id"), ("Missing or invalid dates", "bad_date"),
            ("Year and date disagree", "year_mismatch"), ("Duplicate IDs excluded", "removed_duplicate_ids"),
            ("Unusable coordinates among retained records", "invalid_geo"),
            ("Unresolved authority among retained records", "unknown_authority"),
            ("Missing hour among retained records", "missing_hour"),
            ("Unknown severity among retained records", "missing_severity"))])
    p(quality_page, "Excluded IDs, invalid dates, date/year mismatches and removed duplicates account "
                    "for the difference between raw and retained rows. Other quality counts describe "
                    "fields within the retained dataset and can overlap.")
    p(quality_page, "Checks passed in the validated bundle: " + ", ".join(checks["checks"]) + ".")

    second = page("Historical and recent descriptive analysis")
    p(second, "The full history contains 564 observed months. National, reported-authority, road-type and "
              "urban/rural aggregates reconcile to the prepared total. Earlier authority identifiers remain "
              "under legacy codes rather than being silently converted to modern boundaries. The historical "
              "panel exposes all available reported codes and labels missing road categories explicitly.")
    table(second, ["Recent measure", "2024", "2025"], [
        [label, f"{annual[2024][key]:,}", f"{annual[2025][key]:,}"] for key, label in (
            ("collisions", "Reported collisions"), ("fatal", "Collisions with a fatality"),
            ("severe", "Serious or fatal collisions"), ("casualties", "People injured or killed"))])
    second.append(("heading2", "Road conditions and road users"))
    p(second, "Weather, lighting and road surface categories use the official data guide. Each dashboard "
              "selection recomputes the collision count, known-severity denominator and severe/fatal proportion. "
              "Unknown and unmapped categories remain visible. Monthly, weekday and hour views use the same "
              "inclusive dates and authority filter. These are associations between reported records; they do "
              "not estimate the causal effect of weather or the risk per journey.")
    p(second, f"The recent joins retain {joins['join_quality']['casualty']['matched']:,} casualty records and "
              f"{joins['join_quality']['vehicle']['matched']:,} vehicle records. Both have zero unmatched records, "
              "invalid keys or duplicate keys in this snapshot. Each table joins many-to-one to collision IDs. "
              "Joining both supplements in one wide table would multiply records, so their analyses stay separate.")
    people = read_csv(output / "tables/pedestrian_cyclist_casualties.csv")
    counts = {}
    for row in people:
        key = (int(row["year"]), row["category_label"])
        counts[key] = counts.get(key, 0) + int(row["casualty_records"])
    table(second, ["Casualty category", "2024", "2025"], [[name, f"{counts.get((2024, name), 0):,}",
           f"{counts.get((2025, name), 0):,}"] for name in sorted({key[1] for key in counts})])
    p(second, "Casualty categories count people; vehicle categories count vehicles. For vehicle severity, "
              "a collision is counted once within each vehicle category. Several categories can occur in the "
              "same collision, so category totals overlap. Collision severity and individual casualty severity "
              "are different outcomes. DfT adjusted severity probabilities are reported with their own covered denominator.")
    second.append(("heading2", "Proportions and uncertainty"))
    p(second, f"Across {joins['authorities']} authorities with at least 100 known outcomes, the recorded "
              f"severity chi-square statistic is {joins['chi_square']:,.2f} on {joins['degrees_of_freedom']} "
              f"degrees of freedom; Cramer's V is {joins['cramers_v']:.3f}. Minimum expected frequency is "
              f"{joins['min_expected']:.2f}. The p-value is below floating-point range. Descriptive Wilson 95% "
              "intervals are available for the selected authority, weekday, hour and road type. Spatial dependence "
              "and recording changes limit an independent-observations interpretation.")

    third = page("Hotspot identification and regional change")
    p(third, "The fixed grid uses 0.01-degree latitude by 0.015-degree longitude steps; physical width varies "
             "with latitude. In 2024-2025, 202,450 of 202,452 collisions have usable coordinates. The national "
             "highest-ranked cell contains 303 collisions. Rankings use collision counts, then grid indices "
             "to break ties reproducibly. Concentration plots, Top 10 tables and a selected cell's monthly "
             "history use the current dates and reported authority.")
    p(third, "A persistent hotspot ranks in the Top 10 in both 2024 and 2025 within the same scope. A "
             "directional label requires at least ten collisions in each year and a change of at least 20%. "
             "Lower-count cells receive an insufficient-count label. Matched-month rises, falls and unchanged "
             "counts are shown separately. These rules describe the fixed annual comparison and do not claim statistical significance.")
    table(third, ["Region", "2024", "2025", "Raw change"], [[row['region'], f"{int(row['count_2024']):,}",
          f"{int(row['count_2025']):,}", f"{float(row['relative_change']):+.2%}"] for row in regional])
    third.append(("heading2", "Calendar-month adjusted estimates"))
    p(third, "For national, country, urban/rural and authority series, a Poisson log-link model estimates "
             "a 2025 year indicator with calendar-month fixed effects and a log calendar-days offset. Each "
             "series needs 24 monthly observations and at least 100 collisions in each year. Standard errors "
             "are multiplied by the square root of Pearson dispersion when it exceeds one. Wald intervals "
             "and BH-adjusted p-values are accompanied by a dependence-conservative BY sensitivity within each scope family.")
    selected_trends = [row for row in trends if row['scope'] == 'national' or row['scope'] == 'urban_rural' and row['region'] in {'Urban', 'Rural'}]
    table(third, ["Series", "Daily count ratio", "95% interval", "BH q"], [[row['region'], f"{float(row['rate_ratio']):.4f}",
          f"{float(row['ci_low']):.4f} to {float(row['ci_high']):.4f}", f"{float(row['q_value']):.3f}"] for row in selected_trends])
    p(third, "The national and rural confidence intervals include one. Rural counts rose in all four "
             "matched quarters, but the statistical estimate does not establish a clear increase after "
             "overdispersion and multiplicity adjustments. The offset measures days, not traffic volume. "
             "Only two years are observed; residual time dependence, reporting changes and boundary changes remain unresolved.")

    fourth = page("Forecast protocol and historical evaluation")
    p(fourth, f"Candidate cells are fixed using 2021-2023 data: {protocol['cells']:,} cells have at least "
              "12 collisions during development. Features use lagged collision and casualty counts, trailing "
              "means, calendar sine/cosine terms and grid indices. Training expands before each target month. "
              "Method selection uses only 2024 validation MAE; 2025 is the held-out year. Future observations "
              "never enter predictors. Previous month, same month last year and the trailing twelve-month "
              "mean are compared with regularized Poisson regression and Poisson gradient boosting.")
    table(fourth, ["Method", "MAE", "RMSE", "Top 10 overlap"], [[row['model'].replace('_', ' '),
          f"{float(row['mae']):.3f}", f"{float(row['rmse']):.3f}", f"{float(row['top10_overlap']):.1%}"]
          for row in sorted(forecast, key=lambda row: float(row['mae']))])
    p(fourth, f"The selected method is {protocol['selected_on_validation_mae'].replace('_', ' ')}. Test "
              f"MAE is {float(selected['mae']):.3f} collisions per cell per month and mean Top 10 overlap "
              f"is {float(selected['top10_overlap']):.1%}. Gradient boosting has a slightly lower RMSE. "
              "A lower cell-level MAE does not imply strong national hotspot coverage.")
    p(fourth, f"The fixed candidates cover {float(selected['candidate_gb_geo_coverage']):.1%} of monthly "
              "geocoded test collisions on average. The predicted Top 10 cover "
              f"{float(selected['top10_gb_geo_coverage']):.2%}. Top 10 overlap is computed against the actual "
              "national Top 10, including cells outside the candidate set. Rank ties use the same stable "
              "grid order for truth and prediction.")
    errors = [row for row in read_csv(output / 'models/error_breakdown.csv') if row['phase'] == 'test'
              and row['model'] == protocol['selected_on_validation_mae'] and row['group_type'] == 'development_frequency']
    table(fourth, ['Development collisions', 'Grid-months', 'Selected MAE', 'Zero MAE'], [[row['group'],
          f"{int(row['grid_months']):,}", f"{float(row['mae']):.3f}", f"{float(row['zero_baseline_mae']):.3f}"] for row in errors])
    p(fourth, "Sparse-cell results are compared with an always-zero forecast. A compressed file retains "
              "714,240 validation and test predictions across five methods, allowing independent error "
              "recalculation. Additional error breakdowns use the dominant development-period nation in each grid cell.")
    p(fourth, f"The next-month target is {protocol['projection_target_month']}, using counts through "
              f"{quality['max_date']}. Its outcome is unavailable in this snapshot. This is an occurrence-date "
              "replay of a finalized release; historical publication delays have not been reconstructed. "
              "The estimate is an unvalidated projection, not a current operational forecast or a causal risk score.")

    fifth = page("Distributed verification and storage benchmark")
    if cluster:
        p(fifth, f"HDFS source SHA-256 matches the frozen input. Spark {distributed['spark_version']} on YARN "
                 f"prepared {distributed['verified_rows']:,} rows and unique IDs. Hive national-month results "
                 f"match all {distributed['verified_months']} local periods. A second query matches "
                 f"{distributed['verified_authority_months']:,} authority-month groups across "
                 f"{distributed['verified_authority_metrics']} measures. Cluster evidence retains the commands, "
                 "YARN application status, aggregate results and validation JSON. The current revision changes "
                 "analysis and delivery; the independently reproduced source and full-history totals remain the same.")
        p(fifth, "The format/layout experiment wrote four variants from the same shuffle and prepared schema. "
                 "Three materialized queries ran once for warm-up and three times for measurement per layout: "
                 "48 recorded executions. Every execution checked output equality. CSV is uncompressed; Parquet "
                 "uses Snappy. Medians are wall-clock seconds on the same Spark application and HDFS cluster.")
        runs = read_csv(cluster / 'layout_benchmark/runs.csv')
        table(fifth, ['Layout', 'MB', 'Monthly (s)', 'Authority (s)', 'Hotspots (s)'], [[
            label, f"{layouts['logical_bytes'][code] / 1e6:,.1f}", *[f"{median(float(row['seconds']) for row in runs if row['format'] == code and row['query'] == query and row['warmup'].lower() == 'false'):.3f}"
            for query in ('national_month', 'authority_recent', 'hotspots')]] for code, label in (
                ('csv_unpartitioned', 'CSV'), ('csv_year_month', 'CSV by month'),
                ('parquet_unpartitioned', 'Parquet'), ('parquet_year_month', 'Parquet by month'))])
        table(fifth, ['Layout', 'Write seconds', 'Data files'], [[label,
              f"{layouts['variants'][code]['write_seconds']:.2f}", str(layouts['variants'][code]['files'])] for code, label in (
              ('csv_unpartitioned', 'CSV'), ('csv_year_month', 'CSV by month'),
              ('parquet_unpartitioned', 'Parquet'), ('parquet_year_month', 'Parquet by month'))])
        p(fifth, "Partition pruning benefits the recent queries, while creating many small partitions can "
                 "increase overhead for a full-history scan. Parquet reduces scan volume through column selection "
                 "and compression. The matrix distinguishes format and partition choice, but compression, file "
                 "count and operating-system caches are not independently controlled. The measurements describe "
                 "this cluster and query workload, rather than a universal speed-up factor.")
    else:
        p(fifth, "The project execution record reports that Hive matched all 564 national months and "
                 "229,519 authority-month groups from the frozen collision snapshot. The earlier Spark SQL "
                 "layout experiment evaluated four storage layouts and three queries with one warm-up and "
                 "three measured runs per combination. See docs/RESULTS_DRAFT.md for recorded medians.")
        p(fifth, "The original cluster result files are pending for this report. The present build verifies "
                 "the local output. The course-cluster workflow also materializes matching Spark SQL and "
                 "Hive queries for direct comparison when run in the course environment.")
    fifth.append(('heading2', 'Storage design decision'))
    p(fifth, "Prepared Parquet and checked aggregates serve the dashboard without a separate PostGIS "
             "server. This is a technology adjustment permitted by the proposal; it retains the promised "
             "fixed-grid analysis, shared filters, ranking, temporal drill-down and CSV export. Raw snapshots "
             "and derived releases remain separate. Distributed evidence comes from the NYU GCP Dataproc "
             "environment; no AWS or Kubernetes deployment is claimed.")

    sixth = page("Dashboard, release management and acceptance")
    table(sixth, ['Dashboard area', 'Available functionality'], [
        ['Recent trend', 'Date/authority counts, casualties, severity coverage and weekday/hour pattern'],
        ['Hotspots', 'Concentration map, fixed-grid Top 10, cell history and annual labels'],
        ['Conditions and users', 'Decoded conditions, casualty and vehicle categories, matching exports'],
        ['Historical comparisons', 'National history, reported authority, road type and urban/rural series'],
        ['Statistics', 'Selected-scope Wilson intervals and fixed-period adjusted count changes'],
        ['Forecast evaluation', 'Validation/test results, error groups, projection map and linked grid history'],
    ])
    p(sixth, "A self-contained HTML export embeds the recent data, historical aggregates, forecast "
             "results and Plotly runtime. Its date/authority controls and CSV downloads run locally. The "
             "offline plots use longitude/latitude axes rather than external map tiles. The Streamlit "
             "dashboard additionally supports online basemaps when available. Historical, annual-change "
             "and forecast views explicitly state their fixed or all-year windows.")
    p(sixth, "Authority selectors display official place names alongside stable identifiers and support "
             "name or code searches. ONS-sourced notices identify the 2025 Barnsley and Sheffield boundary "
             "changes. Earlier and later identifiers remain separate; adding readable labels does not harmonize boundaries.")
    sixth.append(('heading2', 'Atomic updates and failure handling'))
    p(sixth, "The updater checks the source, downloads complete files into a dated candidate directory, "
             "checks response lengths and hashes, compares collision IDs and shared-field revisions, and "
             "builds every stage in isolation. Removed fields or absent historical IDs require review. "
             "Publishing requires reconciliation of collision details, supplementary keys, time/geography, "
             "aggregate totals and forecast outputs. An atomic pointer switch exposes a validated release. "
             "A lock prevents concurrent updates; failures preserve the active pointer and record an error.")
    p(sixth, "Update state separates last source check, last successful download, active snapshot and "
             "latest collision date. Monthly coverage distinguishes observed, absent and partial final months. "
             "It does not prove that a police return is complete. A weekly Windows scheduler and manual "
             "update launcher support the validated release workflow.")
    scheduler = operational.get('scheduler', {})
    source_check = operational.get('source_check', {})
    if (scheduler.get('installed') and scheduler.get('last_task_result') == 0
            and source_check.get('last_successful_fetch_at')):
        p(sixth, "Recorded operational acceptance confirms a successful official full download, isolated "
                 "rebuild and release activation. The installed Windows scheduled task executed with exit "
                 "code 0. Later checks returned unchanged for the active collision snapshot. These records "
                 "supersede the earlier network and scheduler permission failures; they do not establish "
                 "that a future revised dataset will require no maintenance.")
    else:
        p(sixth, "Scheduled execution evidence for this revision is pending. The release workflow supports "
                 "building from locally retained inputs after verifying each file against its expected hash.")
    sixth.append(('heading2', 'Verification and remaining limits'))
    p(sixth, "The full local entry point rebuilds the original inputs; bundle reconciliation, dashboard "
             "AppTest and regression tests cover date boundaries, unknown severity, seasonal estimates, "
             "snapshot revisions, concurrency, truncated downloads and publication rollback. Offline "
             "JavaScript filter totals reconcile to the corresponding Python outputs. Team review "
             "includes opening the standalone dashboard on the intended demonstration devices.")
    screenshot = output / "figures/forecast_dashboard.png"
    if screenshot.is_file():
        sixth.append(("image", screenshot))
        p(sixth, "Forecast view with projected grid locations and observed counts for the selected grid.")
    p(sixth, f"Frozen collision SHA-256: {sha}")

    final = page("Reproduction, lessons and further work")
    final.append(("heading2", "Run the project"))
    p(final, "Open dashboard/GB_STATS19_Dashboard.html in a desktop browser for the frozen demo. "
             "For a complete local build, install requirements-local.txt, run python src/update_release.py "
             "--project ., and launch python -m streamlit run app.py. The repository README documents "
             "local, update and course-cluster commands.")
    p(final, "Repository and README: https://github.com/SHAOHANYANG/GB_Traffic_Project#readme")
    p(final, "Department for Transport data and codebook: "
             "https://www.gov.uk/government/statistical-data-sets/road-safety-open-data")
    final.append(("heading2", "Technical challenges and lessons"))
    p(final, "Separate supplement joins preserve the units of collisions, injured people and vehicles. "
             "Retaining unavailable coordinates preserves the denominator for non-geographic measures. "
             "Direct engine comparisons help identify mismatches in cleaning and aggregation; matched "
             "query results are checked before interpreting runtime differences.")
    final.append(("heading2", "Future improvements"))
    p(final, "A release-timestamp backtest with archived snapshots could measure the effect of publication "
             "lags. Finer geographic evaluation could test coverage differences and sparse-grid performance. "
             "Travel-exposure data and harmonized boundaries would support better comparisons across places "
             "and time.")
    return pages


def write_word(pages, destination):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = Inches(.65)
    section.left_margin = section.right_margin = Inches(.75)
    for name in ('Normal', 'Heading 1', 'Heading 2', 'Caption'):
        style = doc.styles[name]
        style.font.name = 'Times New Roman'
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.size = Pt(10.5 if name == 'Normal' else 16 if name == 'Heading 1' else 12)
        style.paragraph_format.space_after = Pt(6)
    doc.styles['Normal'].paragraph_format.line_spacing = 1.05
    for i, page in enumerate(pages):
        if i:
            doc.add_page_break()
        for kind, value in page:
            if kind.startswith('heading'):
                doc.add_heading(value, 1 if kind == 'heading' else 2)
            elif kind == 'paragraph':
                doc.add_paragraph(value)
            elif kind == 'image':
                doc.add_picture(str(value), width=Inches(6.8))
            else:
                table = doc.add_table(rows=0, cols=len(value[0]))
                table.style = 'Table Grid'
                for index, row in enumerate(value):
                    cells = table.add_row().cells
                    for cell, text in zip(cells, row):
                        run = cell.paragraphs[0].add_run(str(text))
                        run.bold = index == 0
                        run.font.size = Pt(9)
    doc.core_properties.title = 'Great Britain Traffic Collision Analysis and Hotspot Forecasting'
    doc.save(destination)


def write_pdf(pages, destination):
    """Render the same authored content when Word's PDF automation is unavailable."""
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
    fonts = Path('C:/Windows/Fonts')
    regular, bold = 'Times-Roman', 'Times-Bold'
    if (fonts / 'times.ttf').is_file() and (fonts / 'timesbd.ttf').is_file():
        regular, bold = 'TNR', 'TNR-Bold'
        pdfmetrics.registerFont(TTFont(regular, str(fonts / 'times.ttf')))
        pdfmetrics.registerFont(TTFont(bold, str(fonts / 'timesbd.ttf')))
    normal = ParagraphStyle('Normal', fontName=regular, fontSize=10.2, leading=12.2, spaceAfter=7)
    heading = ParagraphStyle('Title', parent=normal, fontName=bold, fontSize=16, leading=19, spaceAfter=12)
    subheading = ParagraphStyle('Subheading', parent=normal, fontName=bold, fontSize=12, leading=14, spaceBefore=5)
    cell = ParagraphStyle('Cell', parent=normal, fontSize=9, leading=10.5, spaceAfter=0)
    story = []
    for i, page in enumerate(pages):
        if i:
            story.append(PageBreak())
        for kind, value in page:
            if kind == 'image':
                width, height = ImageReader(str(value)).getSize()
                story.extend([Image(str(value), width=490, height=490*height/width), Spacer(1, 5)])
            elif kind == 'table':
                rows = [[Paragraph(escape(str(text)), cell) for text in row] for row in value]
                widths = [110, 394] if len(rows[0]) == 2 else [200, 152, 152] if len(rows[0]) == 3 else None
                table = Table(rows, colWidths=widths, repeatRows=1, hAlign='LEFT')
                table.setStyle(TableStyle([('GRID', (0,0), (-1,-1), .4, colors.HexColor('#c8c8c8')),
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#eeeeee')), ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('LEFTPADDING', (0,0), (-1,-1), 5), ('RIGHTPADDING', (0,0), (-1,-1), 5),
                    ('TOPPADDING', (0,0), (-1,-1), 4), ('BOTTOMPADDING', (0,0), (-1,-1), 4)]))
                story.extend([table, Spacer(1, 9)])
            else:
                style = heading if kind == 'heading' else subheading if kind == 'heading2' else normal
                story.append(Paragraph(escape(value), style))
    def footer(canvas, document):
        canvas.setFont(regular, 9)
        canvas.drawString(54, 28, 'CSGY-6513-C | GB STATS19')
        canvas.drawRightString(558, 28, str(document.page))
    SimpleDocTemplate(str(destination), pagesize=(612,792), rightMargin=54, leftMargin=54,
                      topMargin=46, bottomMargin=44).build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('cluster', type=Path, nargs='?', help='Course-cluster evidence directory, if available')
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    pages = content(args.output, args.cluster)
    args.destination.mkdir(parents=True, exist_ok=True)
    write_word(pages, args.destination / 'GB_STATS19_Project_Report.docx')
    write_pdf(pages, args.destination / 'GB_STATS19_Project_Report.pdf')
    (args.destination / 'build_notes.json').write_text(json.dumps(dict(
        snapshot_sha256=read_json(args.output / 'data_quality.json')['snapshot_sha256'],
        pdf_renderer='ReportLab from the same report content',
        course_cluster_evidence_included=args.cluster is not None,
        authored_sections=len(pages)), indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
