# JARVIS OVERKILL — setup satu perintah (Windows)
# Pakai dari PowerShell (di luar folder repo):
#   irm https://raw.githubusercontent.com/jackyjeky/jarvis-overkill/main/install.ps1 | iex
# Atau dari dalam repo:  powershell -ExecutionPolicy Bypass -File .\install.ps1
# Parameter: -InstallDir <path> (default: $HOME\jarvis-overkill)
#            -Google (setelah clone, buka wizard OAuth Google Workspace)
#            -Start (jalankan setelah setup)
param(
  [string]$InstallDir = "$HOME\jarvis-overkill",
  [switch]$Google,
  [switch]$Start
)
$ErrorActionPreference = "Stop"
$RepoUrl = "https://github.com/jackyjeky/jarvis-overkill.git"

function Ok($m)   { Write-Host "  OK   $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  WARN $m" -ForegroundColor Yellow }
function Die($m)  { Write-Host "  FAIL $m" -ForegroundColor Red; exit 1 }

Write-Host "`n=== JARVIS OVERKILL — setup ===" -ForegroundColor Cyan

# 1) Clone / update
if (Test-Path "$InstallDir\.git") {
  Write-Host "Repo sudah ada di $InstallDir — pull terbaru..."
  git -C $InstallDir pull --ff-only | Out-Null
  Ok "Diperbarui"
} elseif (Test-Path $InstallDir) {
  Die "Folder $InstallDir sudah ada tapi bukan repo git. Pakai -InstallDir lain atau hapus manual."
} else {
  Write-Host "Clone repo..."
  git clone $RepoUrl $InstallDir | Out-Null
  Ok "Clone selesai -> $InstallDir"
}
Set-Location $InstallDir
if (-not (Test-Path ".\server.py")) { Die "server.py tidak ditemukan — clone gagal?" }

# 2) Dependensi prasyarat (hanya cek, tidak install diam-diam apa pun)
Write-Host "`nMemeriksa prasyarat..."
foreach ($pair in @(
    @{ Name = "Python 3.11+"; Cmd = "python" },
    @{ Name = "Git";         Cmd = "git" },
    @{ Name = "OpenCode";    Cmd = "opencode" }
)) {
  if (Get-Command $pair.Cmd -ErrorAction SilentlyContinue) { Ok $pair.Name } else { Warn "$($pair.Name) TIDAK ditemukan di PATH" }
}
if (Get-Command python -ErrorAction SilentlyContinue) {
  python --version | ForEach-Object { Write-Host "       $_" -ForegroundColor DarkGray }
}
if (-not (Get-Command opencode -ErrorAction SilentlyContinue)) {
  Warn "OpenCode belum terpasang. Install: npm i -g opencode-ai  (lalu restart terminal)"
}
$chromeCandidates = @(
  "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles}\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
)
$chrome = $chromeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($chrome) { Ok "Chrome ($chrome)" } else { Warn "Chrome tidak ditemukan — voice input butuh Chrome/Chromium (Firefox bisa untuk teks saja)" }

# 3) Check Python bisa compile server
python -m py_compile server.py
if ($LASTEXITCODE -eq 0) { Ok "server.py valid" } else { Die "server.py gagal compile" }

# 4) Env template (TIDAK menulis secret apa pun — hanya petunjuk)
Write-Host "`nEnv var yang dibutuhkan (sekali, di PowerShell/CMD):"
Write-Host '  setx GOOGLE_MCP_CLIENT_ID "isi-client-id"'
Write-Host '  setx GOOGLE_MCP_CLIENT_SECRET "isi-client-secret"'
Write-Host '  # opsional: GITHUB_PERSONAL_ACCESS_TOKEN, FISH_API_KEY, JARVIS_MODEL, JARVIS_PORT'
if (-not [Environment]::GetEnvironmentVariable('GOOGLE_MCP_CLIENT_ID','User')) {
  Warn "GOOGLE_MCP_CLIENT_ID belum ter-set — Gmail/Calendar MCP belum akan login sampai ini diisi (langkah 3 di README)."
} else { Ok "GOOGLE_MCP_CLIENT_ID terdeteksi" }

Write-Host "`nSetup selesai. Langkah berikutnya:"
Write-Host "  1. (sekali) buat OAuth client Google — lihat README bagian 'MCP Google'"
Write-Host "  2. setx env var di atas, lalu BUKA TERMINAL BARU"
Write-Host "  3. Jalankan:  .\start.ps1   (atau double-click 'Jarvis App Mode.cmd')"
if ($Google) {
  Write-Host "`nMembuka wizard OAuth Google (personal mode)..."
  Start-Process "https://console.cloud.google.com/auth/overview/personal?clientType=desktop&isAgent=true"
  Write-Host "Setelah Client ID/Secret dibuat: setx kedua env var, buka terminal baru, lalu:"
  Write-Host "  opencode mcp auth gmail --standalone"
  Write-Host "  opencode mcp auth google-calendar --standalone"
}
if ($Start) {
  Write-Host "`nMenjalankan Jarvis..."
  & ".\start.ps1"
} else {
  Write-Host "`nSelesai. Selamat datang di JARVIS OVERKILL." -ForegroundColor Green
}
