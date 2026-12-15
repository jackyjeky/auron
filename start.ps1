# JARVIS OVERKILL — jalanin server + buka HUD (satu perintah)
# Pakai:  .\start.ps1            (server + Chrome App Mode)
#         .\start.ps1 -NoBrowser (server saja)
param([switch]$NoBrowser)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# Bersihkan server lama (hindari numpuk proses di port 8765)
Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -like '*server.py*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1

$env:JARVIS_BRAIN = if ($env:JARVIS_BRAIN) { $env:JARVIS_BRAIN } else { "auto" }
if (-not $env:JARVIS_PORT) { $env:JARVIS_PORT = "8765" }
# Env user dari setx (GOOGLE_MCP_*, dll.) dibaca server dari registry,
# jadi tidak perlu re-login Windows hanya untuk itu.

Write-Host "Menyalakan JARVIS OVERKILL di http://127.0.0.1:$env:JARVIS_PORT ..." -ForegroundColor Cyan
$server = Start-Process python -ArgumentList "server.py" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 2
try {
  $h = Invoke-RestMethod "http://127.0.0.1:$env:JARVIS_PORT/health" -TimeoutSec 10
  Write-Host "  OK   health: $($h | ConvertTo-Json -Compress)" -ForegroundColor Green
} catch {
  Write-Host "  WARN health check gagal — cek python/server.py" -ForegroundColor Yellow
}

if (-not $NoBrowser) {
  $chromeCandidates = @(
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles}\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
  )
  $chrome = $chromeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
  if ($chrome) {
    Start-Process $chrome -ArgumentList "--app=http://127.0.0.1:$env:JARVIS_PORT --window-size=1280,800"
    Write-Host "  OK   Chrome App Mode dibuka (window PID server: $($server.Id))" -ForegroundColor Green
  } else {
    Start-Process "http://127.0.0.1:$env:JARVIS_PORT"
    Write-Host "  OK   Browser default dibuka" -ForegroundColor Green
  }
}
Write-Host "Tekan Ctrl+C di terminal ini tidak mematikan server (hidden). Matikan: .\stop.ps1" -ForegroundColor DarkGray
