$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Error "Create .venv first: python -m venv .venv"
}

& $venvPython -m pip install -q -r (Join-Path $PSScriptRoot "requirements.txt")
& $venvPython -m pytest $PSScriptRoot -v