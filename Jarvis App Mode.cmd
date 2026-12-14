@echo off
setlocal
cd /d "%~dp0"

curl.exe -s --max-time 2 http://127.0.0.1:8765/health >nul 2>&1
if errorlevel 1 (
  echo Menyalakan server JARVIS OVERKILL...
  start "JARVIS OVERKILL Server" /min python server.py
  timeout /t 2 /nobreak >nul
)

set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"

start "" "%CHROME%" --app=http://127.0.0.1:8765 --window-size=1280,800
endlocal
