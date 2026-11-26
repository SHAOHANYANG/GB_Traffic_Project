@echo off
setlocal
cd /d "%~dp0"
set "DASHBOARD_PYTHON=D:\anaconda\python.exe"
if not exist "%DASHBOARD_PYTHON%" set "DASHBOARD_PYTHON=python"
"%DASHBOARD_PYTHON%" src\update_release.py
if errorlevel 1 exit /b 1
