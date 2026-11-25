<#
.SYNOPSIS
    Starts the FastAPI backend (new window) and the Streamlit frontend (this window).

.DESCRIPTION
    Uses the project's virtual environment directly, so no activation is needed.
    Close the API window (or press Ctrl+C here, then close it) to stop everything.
#>
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Virtual environment not found. Run scripts\setup_project.ps1 first." -ForegroundColor Red
    exit 1
}

Write-Host "Starting API on http://127.0.0.1:8000 (docs: http://127.0.0.1:8000/docs)..." -ForegroundColor Cyan
$apiCommand = "Set-Location '$ProjectRoot'; & '$venvPython' -m uvicorn demandpilot.api.main:app --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $apiCommand
Start-Sleep -Seconds 4

Write-Host "Starting Streamlit on http://localhost:8501 ..." -ForegroundColor Cyan
& $venvPython -m streamlit run frontend/app.py
