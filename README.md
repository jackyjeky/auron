# AURON

All-powerful local agent assistant for Windows PC — **OpenCode** brain, Voice Core HUD,
official Google MCP, verified window control, instant actions, background tasks & routines,
and automatic secret redaction. Built with Python stdlib only (no web framework):
one `server.py`, one `dashboard.html`, one `window_ctl.ps1`.

> Inspired by: Cindy Zhu's JARVIS tutorial, Mark LVIII HUD (FatihMakes),
> Jarvis Desktop (Concept Bytes), and OpenUltron (OpenJarvis/Stanford).
> Every feature is reimplemented in this local stack — not a fork.
> References: https://github.com/FatihMakes/Mark-LVIII ·
> https://github.com/codeWithNitish01/OpenUltron ·
> https://www.jarvisdesktop.com · https://cindyzhu.com.au

## Features

| Area | Contents |
|---|---|
| **Agent brain** | OpenCode `run --standalone` (JSON) — does the work with tools until done + verifies; intent-only replies are forced to actually execute |
| **Voice Core HUD** | Standby → Listening → Thinking → Speaking; click the orb to talk, try-asking buttons, LOOK panel (color/background/motion), compact dock |
| **Window control** | minimise / maximise / restore / snap left-right / focus / list **by app name**, every action read back from the OS (`window_ctl.ps1`); Auron's own window is never touched |
| **Instant actions** | clock/date, volume (set/up/down/mute + verification), brightness, media keys, screen lock, screenshot, clipboard read/write, undo for file/clipboard actions |
| **Open anything** | apps from Start Menu/install folders/PATH (real resolver), folders (incl. aliases: documents/downloads/desktop/pictures/music/videos), files, URLs |
| **Background tasks** | long jobs run in the background, results saved (`/tasks`, HUD TASKS panel) |
| **Routines** | scheduled (`every_minutes` / `at HH:MM`) — e.g. a morning brief every day |
| **MCP (OpenCode)** | Gmail, Google Calendar (+ official Google Drive/Docs/Sheets/Slides/Chat/Tasks/People) via your own OAuth client; Notion, RevenueCat, Metricool, Buffer, Meta Ads, Fish Audio, GitHub — all disabled until you sign in one by one |
| **Morning brief** | skill + `/brief` command: calendar + inbox (drafts only, never sends) + top-3 priorities + one thing to know, in English or Indonesian per your AGENTS.md |
| **Security** | OTP/card/API-key/token redaction on every reply; drafts-only for externals; explicit approval for shutdown/restart/permanent delete/send/post/pay; localhost-only; secrets only via env vars (`GOOGLE_MCP_CLIENT_ID/SECRET`, `GITHUB_PERSONAL_ACCESS_TOKEN`, `FISH_API_KEY`, `JARVIS_MODEL`) |
| **Real HUD data** | system status (CPU/mem/disk/uptime/processes from the OS), Open-Meteo weather, live window list, connector status from `jarvis_data.js` |
| **Face Lock** | screen locks until your face is recognized locally (browser camera, no frames leave the machine) or you enter a PIN (SHA-256 hash + salt) |
| **Plugins** | one Python file per feature in `plugins/` — auto-loaded at boot, safe helper API (`run_ps/launch/redact/log_undo`) |

## Quick start (one command)

In Windows PowerShell, from any folder — everything (clone + dependency check + env template) in one line:

```powershell
irm https://raw.githubusercontent.com/jackyjeky/auron/main/install.ps1 | iex
```

Then run:

```powershell
cd $HOME\auron
.\start.ps1            # server + Chrome App Mode (app window, no tabs)
# or: double-click "Auron App Mode.cmd"
```

Stop anytime: `.\stop.ps1`

Prerequisites (checked by `install.ps1`, never silently installed): Python 3.11+, Git,
OpenCode (`npm i -g opencode-ai`), Chrome (voice input; Firefox works for text).
The installer never writes secrets — Gmail/Calendar need your own OAuth client (3 steps below, once).

## Running (manual)

Needs: Windows, Python 3.11+, OpenCode (`opencode` in PATH), Chrome (voice input).

```powershell
git clone https://github.com/jackyjeky/auron.git
cd auron
python server.py
```

Then open <http://localhost:8765> in Chrome.

- **Click the Voice Core / 🎙 TALK** — speak (Chrome only; Firefox uses the text box).
- **Type in the "Ask Auron…" box** — same path, no mic.
- Fast commands executed deterministically by the server: `open <app/folder/file>`,
  `minimise <app>`, `snap <app> to the left`, `list windows`, `what time is it`,
  `volume`, `set volume to 40%`, `screenshot`, `task: <long job>`, `list tasks`, `undo`.
  (Indonesian command words are also accepted.)

## Google MCP (Gmail/Calendar/etc.)

Google's official remote MCP servers at `https://<service>mcp.googleapis.com/mcp/v1` —
standard MCP + OAuth, not Claude-specific. One-time setup (your personal account, free, no app verification):

1. Open Google Cloud personal mode (type **Desktop app**, tick *"Use this client for an AI-powered agent"*):
   https://console.cloud.google.com/auth/overview/personal?clientType=desktop&isAgent=true
2. Copy Client ID & Secret into user env vars (**never commit/paste secrets into chat**):
   ```powershell
   setx GOOGLE_MCP_CLIENT_ID "your-client-id"
   setx GOOGLE_MCP_CLIENT_SECRET "your-client-secret"
   ```
   The config reads them via `{env:…}`. Tip: enable the Gmail/Calendar MCP services + APIs in the same project.
3. Enable only the services you need in `opencode.json`, one at a time, restart your terminal, then:
   ```powershell
   opencode mcp auth gmail --standalone
   opencode mcp auth google-calendar --standalone
   ```
   (`--standalone` matters on Windows: a long-running service may read stale env.)
4. Test **read-only** first, compare against the real source, then mark `online: true` in `jarvis_data.js`.

Official docs: https://developers.google.com/workspace/guides/configure-mcp-servers

## Ecosystem (everything is in this repo)

Clone = get it all. Nothing external is required besides OpenCode + Chrome:

| Component | File | Role |
|---|---|---|
| Agent brain | `server.py` (→ `opencode run --standalone`) | do the work with tools + verify; force-execute intent-only replies |
| Voice Core HUD | `dashboard.html` | states, system status, weather, connectors, Windows/SHOT/TASKS drawers, LOOK panel |
| Window control | `window_ctl.ps1` | minimise/maximise/restore/snap/focus/list by app name, verified read-back |
| Instant actions | `server.py` (`try_instant_action`) | clock, volume, brightness, media, lock, screenshot, clipboard, undo, shutdown guard |
| Background tasks | `server.py` (`/tasks`) | long jobs in the background, results saved |
| Routines | `server.py` (`/routines`, `routines.json`) | scheduled (`every_minutes` / `at HH:MM`) |
| Skill & command | `.opencode/skills/morning-brief/`, `.opencode/command/brief.md` | morning brief from Gmail+Calendar (drafts only) |
| Sub-agent | `.opencode/agent/tom.md` | developer agent for coding/PRs |
| Plugin system | `plugins/*.py` (+ `hello.py`) | one file per feature, auto-loaded |
| Face Lock | `dashboard.html` (local) | face/PIN unlock, all on-device |
| MCP catalog | `opencode.json` | Gmail, Calendar, Drive, Docs, Sheets, Slides, Chat, Tasks, People, Notion, RevenueCat, Metricool, Buffer, Meta Ads, Fish Audio, GitHub, Figma, Canva, Drawio |
| 1-command setup | `install.ps1` / `start.ps1` / `stop.ps1` / `Auron App Mode.cmd` | clone + check + run/stop |
| HUD data | `jarvis_data.js` | the only file you edit day to day |
| Agent context | `AGENTS.md` | rules of the game (auto-read by OpenCode) |

## Layout

```
server.py              — local server, brain routing, tasks/routines loop
dashboard.html         — Voice Core HUD (one file, no build step)
window_ctl.ps1         — verified window control (Win32)
install.ps1/start.ps1/stop.ps1 — one-command setup + run/stop
Auron App Mode.cmd     — Chrome app-window launcher
jarvis_data.js         — daily HUD data (the only file you edit day to day)
AGENTS.md              — agent context & rules (auto-read by OpenCode)
opencode.json          — OpenCode config + MCP catalog (secrets via env vars)
plugins/hello.py       — example plugin (copy & change it)
.opencode/             — /brief command, morning-brief skill, tom sub-agent
brief.txt              — last morning brief output
projects/              — CONTEXT.md per project you work on
tasks/                 — background task results (runtime, gitignored)
```

## Rules of the game

- **Draft first, send later.** Human approval for every permanent external action.
- One MCP at a time; read-only before write; verified before trusted.
- Server listens on `127.0.0.1` only. Never expose it to a network.
- Laptop feeling heavy? Dock **MOTION** → `CALM`/`STILL` (animation stops, panels stay alive),
  or just close Chrome — the server itself is nearly idle.

## License

MIT — see [LICENSE](LICENSE).
