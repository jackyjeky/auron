# JARVIS OVERKILL

Asisten agen lokal serba bisa di PC Windows — otak **OpenCode**, HUD Voice Core,
MCP resmi Google, window control terverifikasi, instant actions, background tasks
& routines, dan redaksi secret otomatis. Dibangun dengan Python stdlib saja
(tanpa framework web): satu file `server.py`, satu file `dashboard.html`.

> Terinspirasi oleh: tutorial JARVIS Cindy Zhu, HUD Mark LVIII (FatihMakes),
> Jarvis Desktop (Concept Bytes), dan OpenUltron (OpenJarvis/Stanford).
> Semua fitur direimplementasikan sendiri di stack lokal ini — bukan fork.
> Repo referensi: https://github.com/FatihMakes/Mark-LVIII ·
> https://github.com/codeWithNitish01/OpenUltron ·
> https://www.jarvisdesktop.com · https://cindyzhu.com.au

## Fitur

| Area | Isi |
|---|---|
| **Otak agen** | OpenCode `run --standalone` (JSON) — kerjakan pakai tool sampai selesai + verifikasi; jawaban intent-only dipaksa eksekusi ulang |
| **Voice Core HUD** | Standby → Listening → Thinking → Speaking, klik inti buat bicara, tombol Try-asking, panel LOOK (warna/latar/motion), dock ringkas |
| **Window control** | minimise / maximise / restore / snap kiri-kanan / focus / list **per nama app**, semua diverifikasi baca-balik (`window_ctl.ps1`), jendela Jarvis sendiri tidak pernah disentuh |
| **Instant actions** | jam/tanggal, volume (set/naik/turun/mute + verifikasi), brightness, media keys, lock layar, screenshot, clipboard baca/tulis, undo untuk aksi file/clipboard |
| **Buka apa saja** | app dari Start Menu/install folder/PATH (resolver sungguhan), folder (termasuk alias: dokumen/unduhan/desktop/gambar/musik/video), file, URL |
| **Background tasks** | tugas panjang jalan di latar, hasilnya tersimpan (`/tasks`, HUD panel TASKS) |
| **Routines** | terjadwal (`every_minutes` / `at HH:MM`) — mis. morning brief tiap pagi |
| **MCP (OpenCode)** | Gmail, Google Calendar (+ Drive/Docs/Sheets/Slides/Chat/Tasks/People resmi Google) via OAuth client sendiri; Notion, RevenueCat, Metricool, Buffer, Meta Ads, Fish Audio, GitHub — semua nonaktif sampai kamu login satu per satu |
| **Morning brief** | skill + command `/brief`: kalender + inbox (draft saja, tidak pernah kirim) + 3 prioritas + satu hal penting, dalam Bahasa Indonesia |
| **Keamanan** | redaksi OTP/kartu/API key/token di semua balasan; draft-only untuk eksternal; approval wajib untuk shutdown/restart/hapus permanen/kirim/posting/bayar; localhost-only; secret hanya lewat env var (`GOOGLE_MCP_CLIENT_ID/SECRET`, `GITHUB_PERSONAL_ACCESS_TOKEN`, `FISH_API_KEY`, `JARVIS_MODEL`) |
| **HUD data real** | status sistem (CPU/mem/disk/uptime/proses dari OS), cuaca Open-Meteo, daftar window live, status connector dari `jarvis_data.js` |

## Quick start (satu perintah)

Di Windows PowerShell, dari folder mana saja — semua (clone + cek dependensi + template env) beres dalam satu baris:

```powershell
irm https://raw.githubusercontent.com/jackyjeky/jarvis-overkill/main/install.ps1 | iex
```

Lalu jalankan:

```powershell
cd $HOME\jarvis-overkill
.\start.ps1            # server + Chrome App Mode (window app, tanpa tab)
# atau: double-click "Jarvis App Mode.cmd"
```

Matikan kapan saja: `.\stop.ps1`

Prasyarat (diperiksa `install.ps1`, tidak di-install diam-diam): Python 3.11+, Git,
OpenCode (`npm i -g opencode-ai`), Chrome (voice input; Firefox bisa untuk teks).
Secret tidak pernah ditulis oleh installer — Gmail/Calendar butuh OAuth client milikmu sendiri
(3 langkah di bawah, sekali saja).

## Menjalankan (manual)

Butuh: Windows, Python 3.11+, OpenCode (`opencode` di PATH), Chrome (untuk voice input).

```powershell
git clone https://github.com/jackyjeky/jarvis-overkill.git
cd jarvis-overkill
python server.py
```

Lalu buka <http://localhost:8765> di Chrome.

- **Klik Voice Core / 🎙 TALK** — bicara (Chrome saja; Firefox pakai kotak teks).
- **Ketik di kotak “Tanya Jarvis…”** — jalur yang sama, tanpa mic.
- Perintah cepat yang langsung dieksekusi server: `buka <app/folder/file>`, `minimise <app>`,
  `snap <app> ke kiri`, `daftar window`, `jam berapa`, `volume berapa`, `set volume ke 40%`,
  `screenshot layar`, `tugas: <teks tugas panjang>`, `daftar tugas`, `undo`.

## MCP Google (Gmail/Calendar/dll.)

Endpoint resmi Google `https://<layanan>mcp.googleapis.com/mcp/v1` — standar MCP + OAuth,
bukan khusus Claude. Setup sekali (akun pribadimu, gratis, tanpa verifikasi app):

1. Buka personal-mode Google Cloud (tipe **Desktop app**, centang *“Use this client for an AI-powered agent”*):
   https://console.cloud.google.com/auth/overview/personal?clientType=desktop&isAgent=true
2. Salin Client ID & Secret ke env var user (**jangan pernah commit/paste secret ke chat**):
   ```powershell
   setx GOOGLE_MCP_CLIENT_ID "isi-client-id"
   setx GOOGLE_MCP_CLIENT_SECRET "isi-client-secret"
   ```
   Config membacanya lewat `{env:…}`. Tips: aktifkan service Gmail/Calendar MCP + API-nya di project yang sama.
3. Aktifkan layanan yang dibutuhkan di `opencode.json` (`disabled` → hapus/`false`), satu per satu:
   ```powershell
   opencode mcp auth gmail --standalone
   opencode mcp auth google-calendar --standalone
   ```
   (`--standalone` penting di Windows: proses service lama bisa membaca env basi.)
4. Tes **read-only** dulu, cocokkan dengan sumber asli, baru tandai `online: true` di `jarvis_data.js`.

Docs resmi: https://developers.google.com/workspace/guides/configure-mcp-servers

## Ekosistem (semua sudah di repo ini)

Clone repo = dapat semuanya. Tidak ada file eksternal wajib selain OpenCode + Chrome:

| Komponen | File | Fungsi |
|---|---|---|
| Brain agen | `server.py` (→ `opencode run --standalone`) | Eksekusi tugas pakai tool + verifikasi; intent-only dipaksa eksekusi ulang |
| HUD Voice Core | `dashboard.html` | Standby→Listening→Thinking→Speaking, status sistem, cuaca, connectors, Windows, SHOT, TASKS, LOOK |
| Window control | `window_ctl.ps1` | minimise/maximise/restore/snap/focus/list per nama app, terverifikasi baca-balik |
| Instant actions | `server.py` (`try_instant_action`) | jam, volume, brightness, media keys, lock, screenshot, clipboard, undo, shutdown guard |
| Background tasks | `server.py` (`/tasks`) | tugas panjang jalan di latar, hasil tersimpan |
| Routines | `server.py` (`/routines`, `routines.json`) | terjadwal (`every_minutes` / `at HH:MM`) — mis. morning brief |
| Skill & command | `.opencode/skills/morning-brief/`, `.opencode/command/brief.md` | morning brief dari Gmail+Calendar (draft saja) |
| Sub-agent | `.opencode/agent/tom.md` | developer agent untuk coding/PR |
| Plugin system | `plugins/*.py` (+ `hello.py`) | satu file per fitur baru, auto-load; helper aman `run_ps/launch/redact/log_undo` |
| Face Lock | `dashboard.html` (lokal) | kunci layar sampai wajah dikenali (kamera browser) atau PIN (hash SHA-256) |
| MCP katalog | `opencode.json` | Gmail, Calendar, Drive, Docs, Sheets, Slides, Chat, Tasks, People, Notion, RevenueCat, Metricool, Buffer, Meta Ads, Fish Audio, GitHub, Figma, Canva, Drawio |
| Setup 1-perintah | `install.ps1` / `start.ps1` / `stop.ps1` / `Jarvis App Mode.cmd` | clone + cek dep + jalan/mati |
| Data HUD | `jarvis_data.js` | satu-satunya file yang diubah sehari-hari |
| Konteks agen | `AGENTS.md` | aturan main (dibaca OpenCode otomatis) |

## Struktur

```
server.py              — server lokal, brain routing, tasks/routines loop
dashboard.html         — HUD Voice Core (satu file, tanpa build)
window_ctl.ps1         — kontrol window terverifikasi (Win32)
install.ps1/start.ps1/stop.ps1 — setup 1-perintah + jalan/mati
Jarvis App Mode.cmd    — launcher window app Chrome
jarvis_data.js         — data HUD harian (satu-satunya file yang diubah sehari-hari)
AGENTS.md              — konteks & aturan agen (dibaca OpenCode otomatis)
opencode.json          — config OpenCode + katalog MCP (secret via env var)
plugins/hello.py       — contoh plugin (salin & ganti isinya)
.opencode/             — command /brief, skill morning-brief, sub-agent tom
brief.txt              — hasil morning brief terakhir
projects/              — CONTEXT.md per proyek yang dikerjakan
tasks/                 — hasil background tasks (runtime, gitignored)
```

## Aturan main

- **Draft dulu, kirim belakangan.** Approval manusia untuk semua aksi eksternal permanen.
- Satu MCP dalam satu waktu; read-only sebelum write; terverifikasi sebelum dipercaya.
- Server hanya listen di `127.0.0.1`. Jangan expose ke jaringan.
- Kalau laptop berat: tombol **MOTION** di dock → `CALM`/`STILL` (animasi berhenti, panel tetap hidup),
  atau matikan Chrome-nya — server-nya sendiri ringan.

## Lisensi

MIT — lihat [LICENSE](LICENSE).
