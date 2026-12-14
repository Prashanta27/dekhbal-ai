# CampusShield AI - One-time setup (Windows PowerShell)
# Usage:  powershell -ExecutionPolicy Bypass -File setup.ps1
# NOTE: ASCII only (Windows PowerShell 5.1 misreads UTF-8 without BOM)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "=== CampusShield AI - Phase 1 Setup ===" -ForegroundColor Cyan

# 1. Python check (3.10+ required: code uses 'X | None' type syntax)
try {
    $ver = python -c "import sys; print('%d.%d' % sys.version_info[:2])"
} catch {
    Write-Host "Python not found. Install Python 3.10+ from python.org (tick 'Add to PATH')." -ForegroundColor Red
    exit 1
}
$major, $minor = $ver.Split(".") | ForEach-Object { [int]$_ }
if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 10)) {
    Write-Host "Python $ver found, but 3.10+ is required." -ForegroundColor Red
    exit 1
}
Write-Host "[1/4] Python $ver OK" -ForegroundColor Green

# 2. Virtual environment
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
Write-Host "[2/4] Virtual environment ready (.venv)" -ForegroundColor Green

# 3. Dependencies (torch is large - first install can take 5-10 minutes)
Write-Host "[3/4] Installing dependencies... (may take several minutes)" -ForegroundColor Yellow
& .\.venv\Scripts\python.exe -m pip install --upgrade pip -q
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt -q
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed." -ForegroundColor Red; exit 1 }
Write-Host "[3/4] Dependencies installed" -ForegroundColor Green

# 4. .env config
if (-not (Test-Path ".env")) {
    Copy-Item .env.example .env
}
Write-Host "[4/4] .env ready" -ForegroundColor Green

Write-Host ""
Write-Host "Setup complete! Quick test:" -ForegroundColor Cyan
Write-Host "  .\.venv\Scripts\Activate.ps1"
Write-Host "  python scripts\run_phase1.py --source output\sample_test.mp4 --display"
