# Development setup on Windows: creates the virtual environment and downloads the models.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { py -3.10 -m venv .venv }
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python scripts\download_models.py
Write-Host "Done. Start the app with run.bat"
