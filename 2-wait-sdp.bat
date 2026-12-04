@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run 0-prepare.bat first.
    pause
    exit /b 1
)
echo Two key diagrams will pop up, then SDP detection starts.
echo Hold the menu button while plugging in USB, release, then press four keys.
echo.
".venv\Scripts\python.exe" sdp_watch.py --wait --open-images
echo.
echo Exit code 0 = SDP detected; 1 = timeout.
pause
