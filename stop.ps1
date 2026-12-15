# Stop AURON (server + close the dashboard window)
Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -like '*server.py*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; Write-Host "Server stopped: $($_.ProcessId)" }
Get-Process chrome -ErrorAction SilentlyContinue |
  Where-Object { $_.MainWindowTitle -like '*J.A.R.V.I.S*' } |
  ForEach-Object { $_.CloseMainWindow() | Out-Null; Write-Host "Auron window closed: $($_.Id)" }
Start-Sleep -Seconds 1
try {
  Invoke-RestMethod "http://127.0.0.1:8765/health" -TimeoutSec 3 | Out-Null
  Write-Host "A server is still on 8765 (check manually)" -ForegroundColor Yellow
} catch {
  Write-Host "AURON is stopped. Port 8765 is free." -ForegroundColor Green
}
