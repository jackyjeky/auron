# AURON — start server + open HUD (one command)
# Use:  .\start.ps1            (server + Chrome App Mode)
#       .\start.ps1 -NoBrowser (server only)
param([switch]$NoBrowser)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# Stop any old server (avoid stacking processes on port 8765)
Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -like '*server.py*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1

if (-not $env:AURON_BRAIN -and $env:JARVIS_BRAIN) { $env:AURON_BRAIN = $env:JARVIS_BRAIN }
if (-not $env:AURON_BRAIN) { $env:AURON_BRAIN = "auto" }
if (-not $env:AURON_PORT -and $env:JARVIS_PORT) { $env:AURON_PORT = $env:JARVIS_PORT }
if (-not $env:AURON_PORT) { $env:AURON_PORT = "8765" }
$env:JARVIS_BRAIN = $env:AURON_BRAIN
$env:JARVIS_PORT = $env:AURON_PORT
# User env from setx (GOOGLE_MCP_*, etc.) is read by the server from the registry,
# so no Windows re-login is needed just for that.

Write-Host "Starting AURON at http://127.0.0.1:$env:AURON_PORT ..." -ForegroundColor Cyan
$server = Start-Process python -ArgumentList "server.py" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 2
try {
  $h = Invoke-RestMethod "http://127.0.0.1:$env:AURON_PORT/health" -TimeoutSec 10
  Write-Host "  OK   health: $($h | ConvertTo-Json -Compress)" -ForegroundColor Green
} catch {
  Write-Host "  WARN health check failed — check python/server.py" -ForegroundColor Yellow
}

if (-not $NoBrowser) {
  $chromeCandidates = @(
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles}\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
  )
  $chrome = $chromeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
  if ($chrome) {
    Start-Process $chrome -ArgumentList "--app=http://127.0.0.1:$env:AURON_PORT --window-size=1280,800"
    Write-Host "  OK   Chrome App Mode opened (server PID: $($server.Id))" -ForegroundColor Green
  } else {
    Start-Process "http://127.0.0.1:$env:AURON_PORT"
    Write-Host "  OK   Default browser opened" -ForegroundColor Green
  }
}
Write-Host "Ctrl+C here does not stop the (hidden) server. Stop it with: .\stop.ps1" -ForegroundColor DarkGray
