# AURON

<p align="center"><img src="docs/logo.svg" width="96" alt="AURON Voice Core"></p>

**A local AI agent for Windows — an OpenCode brain inside a Voice Core HUD. It opens apps, controls windows, reads your inbox, and runs background tasks. Python stdlib only, localhost only.**

![License](https://img.shields.io/github/license/jackyjeky/auron)
![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)

![AURON HUD](docs/hero.png)

> Reimplemented from scratch — inspired by Cindy Zhu's JARVIS tutorial, Mark LVIII, Jarvis Desktop, and OpenUltron. Not a fork.

## Quick start (Windows, one command)

```powershell
irm https://raw.githubusercontent.com/jackyjeky/auron/main/install.ps1 | iex
cd $HOME\auron; .\start.ps1
```

Needs: Python 3.11+, Git, OpenCode (`npm i -g opencode-ai`), Chrome. Stop anytime: `.\stop.ps1`

## What it does

- **Agent brain** — does the work with tools until done, then verifies by reading the result. Intent-only replies are forced to actually execute.
- **Window control** — minimise/maximise/snap/focus/list **by app name**, every action read back from the OS.
- **Instant actions** — clock, volume, brightness, media keys, lock, screenshot, clipboard, undo. No model call.
- **Open anything** — apps, folders, files, URLs (real resolver, never a guess).
- **Background tasks & routines** — long jobs keep running; scheduled briefs fire themselves.
- **MCP** — Gmail, Calendar, GitHub and more via your own OAuth (below). One at a time, read-only first.
- **Morning brief** — calendar + inbox (drafts only, never sends) + top-3 priorities.
- **Face Lock** — locks until your face is recognized locally, or a PIN (SHA-256 hash).
- **Plugins** — one Python file per feature in `plugins/`, auto-loaded.
- **Learn Mode** — say "learn invoice", do the workflow once, say "stop learning". Auron records it, turns it into a skill (`skills/learned/`), and replays it later with new data — stopping before risky clicks for your approval.
- **Safety** — OTP/card/key redaction on every reply; approval required for shutdown/delete/send/pay; secrets only via env vars.

## Google MCP setup (once, ~5 min)

1. Create a personal OAuth client (Desktop app, tick *"Use this client for an AI-powered agent"*):
   https://console.cloud.google.com/auth/overview/personal?clientType=desktop&isAgent=true
2. Save it as env vars (never commit secrets):
   ```powershell
   setx GOOGLE_MCP_CLIENT_ID "your-client-id"
   setx GOOGLE_MCP_CLIENT_SECRET "your-client-secret"
   ```
3. Open a **new** terminal, enable the services you need in `opencode.json`, then:
   ```powershell
   opencode mcp auth gmail --standalone
   opencode mcp auth google-calendar --standalone
   ```

Docs: https://developers.google.com/workspace/guides/configure-mcp-servers

## Layout

```
server.py            — local server + brain routing + tasks/routines
dashboard.html       — Voice Core HUD (one file, no build)
window_ctl.ps1       — verified window control
install/start/stop.ps1, Auron App Mode.cmd — one-command setup & launchers
opencode.json        — MCP catalog (secrets via env vars)
plugins/             — one file per feature (hello.py = example)
.opencode/           — /brief command, morning-brief skill, tom sub-agent
AGENTS.md            — agent rules (auto-read by OpenCode)
jarvis_data.js       — daily HUD data (the file you edit)
```

## License

MIT — see [LICENSE](LICENSE).
