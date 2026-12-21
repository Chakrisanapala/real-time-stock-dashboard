$ErrorActionPreference = "Stop"
if (-not (Test-Path ".venv")) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r backend\requirements.txt
Push-Location frontend
npm install
npm run build
Pop-Location
Write-Host "==> MarketIQ setup complete! Run .\scripts\run_app.ps1" -ForegroundColor Green
