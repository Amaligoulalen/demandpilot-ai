<#
.SYNOPSIS
    Prepares the DemandPilot AI development environment on Windows.

.DESCRIPTION
    - Checks that Python 3.11+ is installed
    - Creates the virtual environment (.venv) only if it does not exist
    - Installs the dependencies from requirements.txt
    - Creates missing data folders and a .env file (never overwrites an existing one)
    - Validates the project structure and prints the next steps

    The script never deletes or overwrites existing files.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\setup_project.ps1
    powershell -ExecutionPolicy Bypass -File scripts\setup_project.ps1 -SkipInstall
#>
param(
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Write-Step($message) { Write-Host "[setup] $message" -ForegroundColor Cyan }
function Write-Ok($message)   { Write-Host "[ ok ] $message" -ForegroundColor Green }
function Write-Fail($message) { Write-Host "[fail] $message" -ForegroundColor Red }

# 1. Python ---------------------------------------------------------------
Write-Step "Checking Python..."
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Fail "Python was not found. Install Python 3.11+ from https://www.python.org/downloads/ and tick 'Add python.exe to PATH'."
    exit 1
}
$versionText = & python -c "import sys; print('{}.{}'.format(sys.version_info[0], sys.version_info[1]))"
$parts = $versionText.Trim().Split(".")
if ([int]$parts[0] -lt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -lt 11)) {
    Write-Fail "Python $versionText found, but 3.11 or newer is required."
    exit 1
}
Write-Ok "Python $versionText"

# 2. Virtual environment --------------------------------------------------
$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    Write-Ok "Virtual environment already exists (.venv), keeping it."
} else {
    Write-Step "Creating virtual environment (.venv)..."
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Write-Fail "Could not create the virtual environment."; exit 1 }
    Write-Ok "Virtual environment created."
}

# 3. Dependencies ---------------------------------------------------------
if ($SkipInstall) {
    Write-Step "Skipping dependency installation (-SkipInstall)."
} else {
    Write-Step "Installing dependencies (this can take a few minutes)..."
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Write-Fail "Dependency installation failed. Check your internet connection and retry."; exit 1 }
    Write-Ok "Dependencies installed."
}

# 4. Folders and .env -----------------------------------------------------
foreach ($dir in @("data\raw", "data\processed", "data\sample", "docs\semaine1\img", "notebooks")) {
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null; Write-Ok "Created $dir" }
}
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Ok "Created .env from .env.example (edit it if you want to enable an LLM key)."
} else {
    Write-Ok ".env already exists, keeping it."
}

# 5. Structure validation -------------------------------------------------
Write-Step "Validating project structure..."
$required = @(
    "README.md", "requirements.txt", "pyproject.toml", ".env.example",
    "src\demandpilot\config.py", "src\demandpilot\data\loader.py",
    "src\demandpilot\forecasting\forecast_service.py", "src\demandpilot\api\main.py",
    "frontend\app.py", "data\sample\sales_sample.csv", "tests\test_forecasting.py",
    "docs\semaine1\1-descriptif.md", "docs\semaine1\2-dataset.md",
    "docs\semaine1\3-maquette.md", "docs\semaine1\4-pipeline.md"
)
$missing = $required | Where-Object { -not (Test-Path $_) }
if ($missing) {
    Write-Fail "Missing files:"
    $missing | ForEach-Object { Write-Host "   - $_" -ForegroundColor Red }
    exit 1
}
Write-Ok "Project structure is complete."

# 6. Quick import check ---------------------------------------------------
if (-not $SkipInstall) {
    & $venvPython -c "import demandpilot, fastapi, streamlit, statsmodels; print('imports ok')"
    if ($LASTEXITCODE -ne 0) { Write-Fail "Imports failed. Re-run without -SkipInstall."; exit 1 }
}

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Next steps:"
Write-Host "  1. Activate the environment : .venv\Scripts\Activate.ps1"
Write-Host "     (if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass)"
Write-Host "  2. Run the tests            : pytest"
Write-Host "  3. Start the app            : powershell -File scripts\run_app.ps1"
Write-Host "     or manually: uvicorn demandpilot.api.main:app --reload   then   streamlit run frontend/app.py"
