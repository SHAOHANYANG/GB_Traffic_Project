@echo off
setlocal
cd /d "%~dp0"

if not defined DASHBOARD_PYTHON (
    set "DASHBOARD_PYTHON=python"
    if exist "D:\anaconda\python.exe" set "DASHBOARD_PYTHON=D:\anaconda\python.exe"
    if exist "%~dp0.venv\Scripts\python.exe" set "DASHBOARD_PYTHON=%~dp0.venv\Scripts\python.exe"
)

echo Starting the Great Britain road collision dashboard.
echo Open http://127.0.0.1:8501 if the browser does not open automatically.
echo Keep this window open while using the dashboard.
echo Press Ctrl+C to stop the server.
echo.

"%DASHBOARD_PYTHON%" -m streamlit run "%~dp0app.py" --server.address 127.0.0.1 --server.port 8501 --server.headless false --server.fileWatcherType none --browser.gatherUsageStats false
if errorlevel 1 (
    echo.
    echo The dashboard could not start. See the error above.
    pause
)
