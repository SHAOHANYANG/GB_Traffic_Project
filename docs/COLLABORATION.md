# Team review and collaboration

This is a working project draft for the group to review before the course demo.

## Start with the dashboard

Download the repository with **Code > Download ZIP**, extract it, and open
`dashboard/GB_STATS19_Dashboard.html` in a current desktop browser.
The HTML is self-contained and does not require Python, a server, or the raw data.
Download the file before opening it; GitHub's file page displays source code rather
than running the dashboard. Treat the page as a frozen snapshot.

Review all six tabs. Try a place-name or authority-code search, select a date
range and an authority, and check that chart labels and downloaded CSVs agree
with the filters. The recent analysis covers 2024-2025; historical summaries
cover 1979-2025. Check the dates shown in each tab before comparing results.

## What is available

- Source acquisition, cleaning, validation and release scripts.
- Historical summaries, recent conditions and road-user analysis.
- Hotspots, statistical comparisons and chronological forecast evaluation.
- A Streamlit dashboard and a self-contained HTML dashboard.
- Spark/Hive validation and benchmark scripts.

The current forecast comparison selects the trailing 12-month mean using 2024
validation. The 2025 test MAE is about 0.698 collisions per candidate cell-month,
and mean monthly Top-10 overlap is about 39.2%. These are evaluation results,
not a guarantee about future performance. The January 2026 projection in this
snapshot has not yet been evaluated against new observations.

## Make changes

After repository write access is enabled, clone it and edit the source
or documentation. You can commit straightforward changes to `main`, or use a
branch and pull request when you would like the others to review a change first.
Send Shaohan your GitHub username to receive an invitation; invitations are not
considered sent or accepted until confirmed in GitHub.

Useful review targets:

- Interpretation, chart labels, filters, geography names and CSV downloads.
- Whether conclusions match the evidence and the proposal.
- Forecast limitations and statistical explanations.
- The demo sequence and presentation wording.

The dashboard HTML is generated. Change the source in `src/dashboard_offline.html`
or `src/dashboard_offline.js`, then regenerate the HTML from the appropriate
validated output directory with `src/export_dashboard.py`. Changes made only
inside the exported HTML will be replaced by the next export.

## Run the live dashboard or rebuild

Install `requirements-local.txt`, obtain the DfT sources listed in
`metadata/source_manifest.json`, and build the output data before starting
Streamlit. The raw data and complete generated output directories are not stored
in Git. See the English quick-start in the repository README.

Review `docs/PROPOSAL_AUDIT.md` for the latest implementation audit and open
items. The project is still in progress. Report preparation is deferred until
the project work and team review are complete. Final submission and demo
arrangements still need the group's confirmation.

## Repository language

Use English for documentation, comments, docstrings, interface text, filenames
and commit messages so every team member can review changes.
