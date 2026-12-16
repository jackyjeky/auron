# AURON — one-command setup (Windows)
# Use from PowerShell (outside the repo folder):
#   irm https://raw.githubusercontent.com/jackyjeky/auron/main/install.ps1 | iex
# Or from inside the repo:  powershell -ExecutionPolicy Bypass -File .\install.ps1
# Parameters: -InstallDir <path> (default: $HOME\auron)
#             -Google (after clone, open the Google Workspace OAuth wizard)
#             -Start (run after setup)
param(
  [string]$InstallDir = "$HOME\auron",
  [switch]$Google,
  [switch]$Start
)
$ErrorActionPreference = "Stop"
$RepoUrl = "https://github.com/jackyjeky/auron.git"

function Ok($m)   { Write-Host "  OK   $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  WARN $m" -ForegroundColor Yellow }
function Die($m)  { Write-Host "  FAIL $m" -ForegroundColor Red; exit 1 }

Write-Host "`n=== AURON — setup ===" -ForegroundColor Cyan

# 1) Clone / update
if (Test-Path "$InstallDir\.git") {
  Write-Host "Repo already exists at $InstallDir — pulling latest..."
  git -C $InstallDir pull --ff-only | Out-Null
  Ok "Updated"
} elseif (Test-Path $InstallDir) {
  Die "Folder $InstallDir exists but is not a git repo. Use a different -InstallDir or remove it manually."
} else {
  Write-Host "Cloning repo..."
  git clone $RepoUrl $InstallDir | Out-Null
  Ok "Clone done -> $InstallDir"
}
Set-Location $InstallDir
if (-not (Test-Path ".\server.py")) { Die "server.py not found — clone failed?" }

# 2) Prerequisites (check only, never silently install anything)
Write-Host "`nChecking prerequisites..."
foreach ($pair in @(
    @{ Name = "Python 3.11+"; Cmd = "python" },
    @{ Name = "Git";         Cmd = "git" },
    @{ Name = "OpenCode";    Cmd = "opencode" }
)) {
  if (Get-Command $pair.Cmd -ErrorAction SilentlyContinue) { Ok $pair.Name } else { Warn "$($pair.Name) NOT found in PATH" }
}
if (Get-Command python -ErrorAction SilentlyContinue) {
  python --version | ForEach-Object { Write-Host "       $_" -ForegroundColor DarkGray }
}
if (-not (Get-Command opencode -ErrorAction SilentlyContinue)) {
  Warn "OpenCode is not installed. Install: npm i -g opencode-ai  (then restart your terminal)"
}
$chromeCandidates = @(
  "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles}\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
)
$chrome = $chromeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($chrome) { Ok "Chrome ($chrome)" } else { Warn "Chrome not found — voice input needs Chrome/Chromium (Firefox works for text only)" }

# 3) Verify server compiles
python -m py_compile server.py
if ($LASTEXITCODE -eq 0) { Ok "server.py valid" } else { Die "server.py failed to compile" }

# 4) Env template (never writes any secret — guidance only)
Write-Host "`nRequired env vars (once, in PowerShell/CMD):"
Write-Host '  setx GOOGLE_MCP_CLIENT_ID "your-client-id"'
Write-Host '  setx GOOGLE_MCP_CLIENT_SECRET "your-client-secret"'
Write-Host '  # optional: GITHUB_PERSONAL_ACCESS_TOKEN, FISH_API_KEY, AURON_MODEL, AURON_PORT (legacy JARVIS_* also accepted)'
if (-not [Environment]::GetEnvironmentVariable('GOOGLE_MCP_CLIENT_ID','User')) {
  Warn "GOOGLE_MCP_CLIENT_ID is not set yet — Gmail/Calendar MCP will not sign in until you fill it (README step 3)."
} else { Ok "GOOGLE_MCP_CLIENT_ID detected" }

Write-Host "`nSetup complete. Next steps:"
Write-Host "  1. (once) create a Google OAuth client — see README 'Google MCP'"
Write-Host "  2. setx the env vars above, then OPEN A NEW TERMINAL"
Write-Host "  3. Run:  .\start.ps1   (or double-click 'Auron App Mode.cmd')"
if ($Google) {
  Write-Host "`nOpening the Google OAuth wizard (personal mode)..."
  Start-Process "https://console.cloud.google.com/auth/overview/personal?clientType=desktop&isAgent=true"
  Write-Host "After creating Client ID/Secret: setx both env vars, open a new terminal, then:"
  Write-Host "  opencode mcp auth gmail --standalone"
  Write-Host "  opencode mcp auth google-calendar --standalone"
}
if ($Start) {
  Write-Host "`nStarting Auron..."
  & ".\start.ps1"
} else {
  Write-Host "`nDone. Welcome to AURON." -ForegroundColor Green
}
