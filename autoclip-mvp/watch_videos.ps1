param(
  [string]$WatchDir = 'D:\视频',
  [string]$ApiBase = 'http://127.0.0.1:8000',
  [int]$ScanSeconds = 120,
  [int]$DurationHours = 24,
  [int]$ClipCount = 3,
  [int]$ClipSeconds = 60,
  [bool]$Vertical = $true,
  [string]$ClipStyle = 'talking-head',
  [string]$TargetPlatforms = 'douyin,xiaohongshu,wechat_video',
  [bool]$ArchiveAfterSuccess = $true,
  [bool]$MoveFailedToFailedDir = $false,
  [int]$MaxRetryCount = 3
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$stateDir = Join-Path $scriptDir 'data'
$statePath = Join-Path $stateDir 'watcher-state.json'
$indexPath = Join-Path $stateDir 'video-index.json'
$logPath = Join-Path $stateDir 'watcher.log'
$pythonExe = Join-Path $scriptDir '.venv\Scripts\python.exe'
$processedDir = Join-Path $WatchDir 'processed'
$failedDir = Join-Path $WatchDir 'failed'

New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
if (Test-Path $WatchDir) {
  New-Item -ItemType Directory -Force -Path $processedDir | Out-Null
  New-Item -ItemType Directory -Force -Path $failedDir | Out-Null
}

function Write-Log([string]$message) {
  $line = "[$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))] $message"
  Add-Content -Path $logPath -Value $line -Encoding UTF8
  Write-Host $line
}

function Load-State {
  if (Test-Path $statePath) {
    $raw = Get-Content $statePath -Raw -Encoding UTF8
    if ($raw) { return $raw | ConvertFrom-Json -AsHashtable }
  }
  return @{ processed = @{} }
}

function Save-State($state) {
  $state | ConvertTo-Json -Depth 10 | Set-Content -Path $statePath -Encoding UTF8
}

function Load-Index {
  if (Test-Path $indexPath) {
    $raw = Get-Content $indexPath -Raw -Encoding UTF8
    if ($raw) {
      $obj = $raw | ConvertFrom-Json -AsHashtable
      if ($obj.entries) { return $obj }
    }
  }
  return @{ entries = @() }
}

function Save-Index($index) {
  $index | ConvertTo-Json -Depth 10 | Set-Content -Path $indexPath -Encoding UTF8
}

function Update-Index([hashtable]$entry) {
  $index = Load-Index
  $entries = @($index.entries)
  $existing = $entries | Where-Object { $_.source_path -eq $entry.source_path }
  if ($existing) {
    $entries = @($entries | Where-Object { $_.source_path -ne $entry.source_path })
  }
  $entries += $entry
  $index.entries = @($entries | Sort-Object updated_at -Descending)
  Save-Index $index
}

function Test-Api {
  try {
    $resp = Invoke-RestMethod -Uri "$ApiBase/health" -Method Get -TimeoutSec 3
    return $resp.ok -eq $true
  } catch {
    return $false
  }
}

function Start-ApiIfNeeded {
  if (Test-Api) { return }
  Write-Log 'API not reachable, starting uvicorn...'
  $proc = Start-Process -FilePath $pythonExe -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $scriptDir -WindowStyle Hidden -PassThru
  Start-Sleep -Seconds 3
  if (-not (Test-Api)) {
    throw "Failed to start API. Spawned PID: $($proc.Id)"
  }
  Write-Log "API started. PID=$($proc.Id)"
}

function New-MultipartContent([string]$filePath, [string]$title) {
  Add-Type -AssemblyName System.Net.Http
  $content = New-Object System.Net.Http.MultipartFormDataContent

  $pairs = @{
    title = $title
    clip_style = $ClipStyle
    target_platforms = $TargetPlatforms
    notes = "$ClipCount clips x $ClipSeconds s, vertical=$Vertical, auto watcher"
  }

  foreach ($key in $pairs.Keys) {
    $stringContent = New-Object System.Net.Http.StringContent($pairs[$key], [System.Text.Encoding]::UTF8)
    $content.Add($stringContent, $key)
  }

  $stream = [System.IO.File]::OpenRead($filePath)
  $fileContent = New-Object System.Net.Http.StreamContent($stream)
  $fileContent.Headers.ContentType = [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse('application/octet-stream')
  $content.Add($fileContent, 'video', [System.IO.Path]::GetFileName($filePath))
  return @{ content = $content; stream = $stream }
}

function Upload-Project([string]$filePath) {
  $title = "$(Split-Path $filePath -LeafBase) 自动剪辑"
  $http = [System.Net.Http.HttpClient]::new()
  $multipart = New-MultipartContent -filePath $filePath -title $title
  try {
    $response = $http.PostAsync("$ApiBase/api/projects/upload", $multipart.content).GetAwaiter().GetResult()
    $body = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    if (-not $response.IsSuccessStatusCode) {
      throw "Upload failed: $body"
    }
    return $body | ConvertFrom-Json -AsHashtable
  } finally {
    $multipart.stream.Dispose()
    $multipart.content.Dispose()
    $http.Dispose()
  }
}

function Start-Run([string]$projectId) {
  $body = @{ clip_count = $ClipCount; target_clip_seconds = $ClipSeconds; vertical = $Vertical } | ConvertTo-Json
  return Invoke-RestMethod -Uri "$ApiBase/api/projects/$projectId/run" -Method Post -ContentType 'application/json' -Body $body
}

function Get-Task([string]$taskId) {
  return Invoke-RestMethod -Uri "$ApiBase/api/tasks/$taskId" -Method Get
}

function Get-ArchiveDestination([string]$sourcePath, [string]$targetDir) {
  $name = [System.IO.Path]::GetFileNameWithoutExtension($sourcePath)
  $ext = [System.IO.Path]::GetExtension($sourcePath)
  $candidate = Join-Path $targetDir ([System.IO.Path]::GetFileName($sourcePath))
  $index = 1
  while (Test-Path $candidate) {
    $candidate = Join-Path $targetDir ("{0}_{1}{2}" -f $name, $index, $ext)
    $index += 1
  }
  return $candidate
}

function Archive-SourceFile([string]$sourcePath, [bool]$success) {
  if (-not (Test-Path $sourcePath)) { return $sourcePath }
  if ($success -and -not $ArchiveAfterSuccess) { return $sourcePath }
  if ((-not $success) -and (-not $MoveFailedToFailedDir)) { return $sourcePath }

  $targetRoot = if ($success) { $processedDir } else { $failedDir }
  if (-not (Test-Path $targetRoot)) {
    New-Item -ItemType Directory -Force -Path $targetRoot | Out-Null
  }
  $destination = Get-ArchiveDestination -sourcePath $sourcePath -targetDir $targetRoot
  Move-Item -LiteralPath $sourcePath -Destination $destination
  return $destination
}

function Get-VideoFiles {
  if (-not (Test-Path $WatchDir)) { return @() }
  return Get-ChildItem $WatchDir -File | Where-Object { $_.Extension -match '^(?i)\.(mp4|mov|mkv|avi|m4v)$' } | Sort-Object LastWriteTime
}

$deadline = (Get-Date).AddHours($DurationHours)
$state = Load-State
Write-Log "Watcher started. dir=$WatchDir duration=${DurationHours}h scan=${ScanSeconds}s"

while ((Get-Date) -lt $deadline) {
  try {
    Start-ApiIfNeeded
    $files = Get-VideoFiles
    foreach ($file in $files) {
      $key = $file.FullName
      $fingerprint = "$($file.Length)|$($file.LastWriteTimeUtc.Ticks)"
      $known = $state.processed[$key]
      if ($known -and $known.fingerprint -eq $fingerprint -and $known.status -eq 'completed') {
        continue
      }
      $retryCount = 0
      if ($known -and $known.retry_count) {
        $retryCount = [int]$known.retry_count
      }
      if ($known -and $known.fingerprint -eq $fingerprint -and $known.status -eq 'failed' -and $retryCount -ge $MaxRetryCount) {
        Write-Log "Skip failed video after max retries: $($file.FullName) retries=$retryCount"
        continue
      }

      Write-Log "Processing: $($file.FullName) retry=$retryCount"
      $project = Upload-Project -filePath $file.FullName
      $task = Start-Run -projectId $project.id
      $state.processed[$key] = @{
        fingerprint = $fingerprint
        status = 'running'
        project_id = $project.id
        task_id = $task.id
        retry_count = $retryCount
        updated_at = (Get-Date).ToString('s')
      }
      Save-State $state

      do {
        Start-Sleep -Seconds 5
        $taskState = Get-Task -taskId $task.id
      } while ($taskState.status -eq 'queued' -or $taskState.status -eq 'running')

      $success = [string]$taskState.status -eq 'completed'
      $archivedPath = Archive-SourceFile -sourcePath $file.FullName -success:$success
      $finalRetryCount = if ($success) { $retryCount } else { $retryCount + 1 }
      $state.processed[$key] = @{
        fingerprint = $fingerprint
        status = [string]$taskState.status
        project_id = $project.id
        task_id = $task.id
        retry_count = $finalRetryCount
        updated_at = (Get-Date).ToString('s')
        archived_path = $archivedPath
      }
      Save-State $state
      Update-Index @{
        source_path = $key
        archived_path = $archivedPath
        status = [string]$taskState.status
        retry_count = $finalRetryCount
        project_id = $project.id
        task_id = $task.id
        publish_dir = (Join-Path $scriptDir ("data\projects\{0}\publish" -f $project.id))
        updated_at = (Get-Date).ToString('s')
      }
      Write-Log "Finished: $($file.Name) status=$($taskState.status) task=$($task.id) archived=$archivedPath retries=$finalRetryCount"
    }
  } catch {
    Write-Log "Watcher error: $($_.Exception.Message)"
  }

  Start-Sleep -Seconds $ScanSeconds
}

Write-Log 'Watcher finished.'
