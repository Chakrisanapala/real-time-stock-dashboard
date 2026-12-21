$ErrorActionPreference = "Stop"
if (-not (Test-Path "frontend\dist")) {
    Push-Location frontend
    npm run build
    Pop-Location
}
Write-Host "==> Starting MarketIQ at http://127.0.0.1:8000 ..." -ForegroundColor Cyan
.\.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000
