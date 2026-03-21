$ErrorActionPreference = 'Stop'

Write-Host '== AutoClip MVP bootstrap ==' -ForegroundColor Cyan

function Resolve-PythonPath {
  $candidates = @(
    'C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe',
    (Get-Command python -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue)
  ) | Where-Object { $_ -and (Test-Path $_) }

  if ($candidates.Count -gt 0) { return $candidates[0] }

  Write-Host 'Python not found. Installing Python 3.11 via winget...' -ForegroundColor Yellow
  winget install -e --id Python.Python.3.11 --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Host
  $fallback = 'C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe'
  if (-not (Test-Path $fallback)) { throw 'Python installation finished but python.exe was not found.' }
  return $fallback
}

function Resolve-FFmpegPath {
  $direct = Get-Command ffmpeg -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue
  if ($direct -and (Test-Path $direct)) { return $direct }

  $fallback = 'C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-essentials_build\bin\ffmpeg.exe'
  if (Test-Path $fallback) { return $fallback }

  Write-Host 'FFmpeg not found. Installing FFmpeg Essentials via winget...' -ForegroundColor Yellow
  winget install -e --id Gyan.FFmpeg.Essentials --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Host
  if (-not (Test-Path $fallback)) { throw 'FFmpeg installation finished but ffmpeg.exe was not found.' }
  return $fallback
}

$pythonCmd = Resolve-PythonPath
$ffmpegCmd = Resolve-FFmpegPath
Write-Host "Using Python: $pythonCmd"
Write-Host "Using FFmpeg: $ffmpegCmd"

if (-not (Test-Path .venv)) {
  & $pythonCmd -m venv .venv
}

$venvPython = Join-Path $PWD '.venv\Scripts\python.exe'
$venvPip = Join-Path $PWD '.venv\Scripts\pip.exe'

& $venvPython -m pip install --upgrade pip
& $venvPip install -r requirements.txt

if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
  Add-Content .env "`nAPP_FFMPEG_BIN=$ffmpegCmd"
  Add-Content .env "`nAPP_FFPROBE_BIN=$($ffmpegCmd -replace 'ffmpeg.exe$', 'ffprobe.exe')"
  Write-Host 'Created .env from .env.example. Fill in API keys before production use.' -ForegroundColor Green
}

Write-Host 'Bootstrap complete.' -ForegroundColor Green
Write-Host 'Next: .\start.ps1' -ForegroundColor Cyan
