"""Run the data-backed dashboard integration check on the approved frozen release."""

import datetime as dt
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

project = Path(__file__).resolve().parents[1]
app = AppTest.from_file(str(project / 'app.py'), default_timeout=180).run()
assert not app.exception, app.exception
assert len(app.tabs) == 6
assert app.selectbox(key=next(box.key for box in app.selectbox if box.label == 'Projected hotspot')).value == 1
assert app.metric[0].value == '202,452', 'This integration fixture covers the approved frozen reporting window'
assert 'Hartlepool (E06000001)' in app.selectbox(key='authority').options
app.text_input(key='authority_search').set_value('WESTMINSTER')
app.run()
assert not app.exception, app.exception
assert 'Westminster (E09000033)' in app.selectbox(key='authority').options
assert 'Hartlepool (E06000001)' not in app.selectbox(key='authority').options
app.checkbox(key='online_basemap').set_value(False)
app.selectbox(key='authority').set_value('E09000033')
app.date_input(key='date_range').set_value((dt.date(2025, 1, 1), dt.date(2025, 3, 31)))
app.run()
assert not app.exception, app.exception
assert app.metric[0].value == '235'
app.text_input(key='authority_search').set_value('no such authority exists')
app.run()
assert not app.exception, app.exception
assert app.selectbox(key='authority').value == 'E09000033'
assert app.metric[0].value == '235'
app.text_input(key='authority_search').set_value('')
app.run()
assert not app.exception, app.exception
assert app.selectbox(key='authority').value == 'E09000033'
tables = [item.value for item in app.dataframe]
conditions = next(frame for frame in tables if 'weather_conditions_label' in frame and 'collision_count' in frame)
assert conditions.collision_count.sum() == 235
national, severity, trend = [item.value for item in app.tabs[4].dataframe]
assert national.iloc[0].to_dict() == {"Local authorities": 339, "Collisions analyzed": 201575, "Cramér’s V": 0.173}
assert list(severity.columns) == ["Local authority", "Total collisions", "Serious or fatal",
                                  "Serious or fatal share", "95% confidence interval"]
assert severity["Total collisions"].sum() == 235
assert "rate_ratio" in trend
assert len(app.get('download_button')) >= 10
labels = [item.label for item in app.get('download_button')]
for name in ['Download road conditions', 'Download casualty categories', 'Download vehicle categories',
             'Download severity intervals', 'Download projected Top 10']:
    assert name in labels
forecast_choice = next(box for box in app.selectbox if box.label == 'Projected hotspot')
forecast_choice.set_value(2)
app.selectbox(key="severity_dimension").set_value("weekday")
app.run()
assert not app.exception, app.exception
assert "Monday" in app.tabs[4].dataframe[1].value["Weekday"].values
assert any(item.value.startswith('Rank 2 ·') for item in app.markdown)


app.selectbox(key="authority").set_value("E08000012")
app.selectbox(key="severity_dimension").set_value("authority")
app.date_input(key="date_range").set_value((dt.date(2024, 1, 1), dt.date(2025, 12, 31)))
app.run()
assert not app.exception, app.exception
assert app.metric[0].value == "1,694"
local = app.tabs[4].dataframe[1].value.iloc[0]
assert local.tolist()[:3] == ["Liverpool", 1694, 376]
assert round(local["Serious or fatal share"], 1) == 22.2
assert local["95% confidence interval"] == "20.3%–24.2%"
print(json.dumps(dict(passed=True, tabs=6, national_collisions=202452, local_quarter_collisions=235,
                      place_name_search=True, retained_selection_after_unmatched_search=True)))
