# Matikan JARVIS OVERKILL (server + tutup window dashboard)
Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -like '*server.py*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; Write-Host "Server dimatikan: $($_.ProcessId)" }
Get-Process chrome -ErrorAction SilentlyContinue |
  Where-Object { $_.MainWindowTitle -like '*J.A.R.V.I.S*' } |
  ForEach-Object { $_.CloseMainWindow() | Out-Null; Write-Host "Window Jarvis ditutup: $($_.Id)" }
Start-Sleep -Seconds 1
try {
  Invoke-RestMethod "http://127.0.0.1:8765/health" -TimeoutSec 3 | Out-Null
  Write-Host "Masih ada server di 8765 (cek manual)" -ForegroundColor Yellow
} catch {
  Write-Host "JARVIS mati. Port 8765 kosong." -ForegroundColor Green
}
