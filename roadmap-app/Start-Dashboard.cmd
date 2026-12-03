@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1
if not errorlevel 1 (
    python -B server.py --port 0 --open-browser
) else (
    py -3 -B server.py --port 0 --open-browser
)
if errorlevel 1 pause
