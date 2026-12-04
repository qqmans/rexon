@echo off
setlocal
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Missing .venv — create it and install requirements first.
    exit /b 1
)

"%PY%" -c "import PyInstaller, pypresence, py7zr, rarfile, PySide6"
if errorlevel 1 (
    echo.
    echo Missing build dependencies. Run:
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
    echo.
    exit /b 1
)

"%PY%" -m PyInstaller Rexon.spec --noconfirm
if errorlevel 1 exit /b 1

set "DIST=dist\Rexon"
if not exist "%DIST%" (
    echo Build output not found: %DIST%
    exit /b 1
)

if exist "LICENSE" copy /Y "LICENSE" "%DIST%\" >nul

if exist "versions.json" (
    copy /Y "versions.json" "%DIST%\" >nul
)

echo.
echo Build complete: %DIST%
endlocal