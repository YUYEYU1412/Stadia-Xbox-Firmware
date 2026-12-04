@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run 0-prepare.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" sdp_watch.py --once
echo.
echo Exit code 0 = a known controller was found; 1 = nothing found.
pause
