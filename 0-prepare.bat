@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo  Stadia flashing environment setup
echo ============================================================
echo.

if exist ".venv\Scripts\python.exe" goto install

echo [1/3] Creating Python virtual environment...
where py >nul 2>nul
if %errorlevel%==0 (
    py -3.12 -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo [!!] Failed to create venv. Install Python 3.12 first.
    if exist "..\工具\python-3.12.10-amd64.exe" (
        echo      Offline pack detected. Run this first, tick "Add python.exe to PATH":
        echo        ..\工具\python-3.12.10-amd64.exe
    ) else (
        echo      Download Python 3.12 from python.org, tick "Add python.exe to PATH".
    )
    pause
    exit /b 1
)

:install
echo [2/3] Installing dependencies...

rem Prefer the offline wheel folder shipped with the offline pack. It may sit
rem next to this folder (..\工具\wheels) or inside it (工具\wheels).
set "WHEELS="
if exist "..\工具\wheels\pyusb-*.whl" set "WHEELS=..\工具\wheels"
if exist "工具\wheels\pyusb-*.whl" set "WHEELS=工具\wheels"

if defined WHEELS (
    echo      offline: %WHEELS%
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links "%WHEELS%" -r requirements.txt
) else (
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --timeout 60 -r requirements.txt
)
if errorlevel 1 (
    echo [!!] pip install failed.
    echo      Online: check network / proxy and retry.
    echo      Offline pack: confirm 工具\wheels exists and matches Python 3.12.
    pause
    exit /b 1
)

if exist ".venv\Lib\site-packages\libusb_package\libusb-1.0.dll" (
    copy /Y ".venv\Lib\site-packages\libusb_package\libusb-1.0.dll" ".venv\Scripts\" >nul
)

echo [3/3] Self-check...
".venv\Scripts\python.exe" -c "import usb, libusb_package, hid, keystone; print('deps OK')"
if errorlevel 1 (
    echo [!!] Self-check failed. Send the error above to AI.
    pause
    exit /b 1
)

echo.
echo Environment is ready. Next: double-click 1-check.bat.
pause
