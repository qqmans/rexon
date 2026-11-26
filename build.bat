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

set "DD_SRC=tools\DepotDownloader"
set "DD_DST=%DIST%\tools\DepotDownloader"
if not exist "%DD_DST%" mkdir "%DD_DST%"

if exist "LICENSE" copy /Y "LICENSE" "%DIST%\" >nul

if exist "%DD_SRC%\DepotDownloader.exe" (
    copy /Y "%DD_SRC%\DepotDownloader.exe" "%DD_DST%\" >nul
    for %%F in ("%DD_SRC%\*.dll") do copy /Y "%%F" "%DD_DST%\" >nul
    for %%F in ("%DD_SRC%\*.json") do copy /Y "%%F" "%DD_DST%\" >nul
    for %%F in ("%DD_SRC%\*.config") do (
        if /I not "%%~nxF"=="account.config" copy /Y "%%F" "%DD_DST%\" >nul
    )
)

if exist "%DD_SRC%\README.txt" (
    copy /Y "%DD_SRC%\README.txt" "%DD_DST%\" >nul
) else if exist "tools\DepotDownloader\README.txt" (
    copy /Y "tools\DepotDownloader\README.txt" "%DD_DST%\" >nul
)

if exist "versions.json" (
    copy /Y "versions.json" "%DIST%\" >nul
)

echo.
echo Build complete: %DIST%
endlocal