@echo off
setlocal
cd /d "%~dp0"
if not defined DASHBOARD_PYTHON (
    set "DASHBOARD_PYTHON=python"
    if exist "D:\anaconda\python.exe" set "DASHBOARD_PYTHON=D:\anaconda\python.exe"
    if exist "%~dp0.venv\Scripts\python.exe" set "DASHBOARD_PYTHON=%~dp0.venv\Scripts\python.exe"
)
"%DASHBOARD_PYTHON%" src\update_release.py %*
if errorlevel 1 exit /b 1
