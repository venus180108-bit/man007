$ErrorActionPreference = 'Stop'

if (-not (Test-Path .venv\Scripts\python.exe)) {
  throw 'Virtualenv not found. Run .\bootstrap.ps1 first.'
}

$envPath = Join-Path $PWD '.env'
if (-not (Test-Path $envPath)) {
  Copy-Item .env.example .env
}

Write-Host 'Starting AutoClip MVP on http://127.0.0.1:8000' -ForegroundColor Cyan
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
