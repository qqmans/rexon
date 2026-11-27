@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
    echo Missing .venv — create it and install requirements first.
    exit /b 1
)

call .venv\Scripts\activate.bat

pyinstaller Rexon.spec --noconfirm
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