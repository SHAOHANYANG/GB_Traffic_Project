# Editing the project

## Dashboard files

- `src/dashboard_offline.html`: page layout and styles.
- `src/dashboard_offline.js`: filters, charts, tables and CSV exports.
- `app.py`: Streamlit dashboard.
- `src/dashboard_data.py`: data loading and shared filtering logic.

Regenerate the standalone HTML after editing its source:

```sh
python src/export_dashboard.py PATH_TO_VALIDATED_OUTPUTS dashboard/GB_STATS19_Dashboard.html
```

`PATH_TO_VALIDATED_OUTPUTS` must contain the processed tables and models.
Do not edit `dashboard/GB_STATS19_Dashboard.html` directly; the next export
will overwrite it.

## Checks

```sh
python -m unittest discover -s tests -v
node tests/check_offline.cjs dashboard/GB_STATS19_Dashboard.html
```

For the local Streamlit app, install the dependencies and build the data first.
Commands are in the [README](../README.md). Raw data and generated output tables
are excluded from Git; the standalone HTML already contains its data snapshot.

## Git

Commit changes to `main`, or use a branch and pull request.
Write documentation, comments and commit messages in English.
