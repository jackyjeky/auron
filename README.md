# AURON

<p align="center"><img src="docs/logo.svg" width="96" alt="AURON Voice Core"></p>

**A local AI agent for Windows — an OpenCode brain inside a Voice Core HUD. It opens apps, controls windows with read-back verification, drafts your morning brief (never sends it), and runs background tasks. Core server: Python stdlib only, bound to 127.0.0.1.**

![License](https://img.shields.io/github/license/jackyjeky/auron)
![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)

![AURON HUD — standby state](docs/hero.png)

## Quick start (Windows, one command)

Review `install.ps1` first, or clone manually. The script checks prerequisites; it installs nothing.

```powershell
irm https://raw.githubusercontent.com/jackyjeky/auron/main/install.ps1 | iex
cd $HOME\auron; .\start.ps1
```

Manual alternative:

```powershell
git clone https://github.com/jackyjeky/auron.git
cd auron
python server.py
```

Open http://localhost:8765 in Chrome. Stop anytime with `.\stop.ps1`.

**Needs:** Windows + PowerShell; Python 3.11+; Git; Node.js/npm + OpenCode (`npm i -g opencode-ai`); Chrome/Chromium only for voice input (text works in modern browsers).

## What it does

- **Agent brain** — works with tools until done, then verifies by reading the result.
- **Window control** — minimise/maximise/snap/focus/list **by app name**, every action read back from the OS.
- **Approval Center** — risky actions wait for your Approve/Deny (once/session/always-rules); timeout means deny.
- **Instant actions** — clock, volume, brightness, media keys, lock, screenshot, clipboard, undo. No model call.
- **Open anything** — apps, folders, files, URLs (real resolver, never a guess).
- **Background tasks & routines** — long jobs keep running; scheduled briefs fire themselves.
- **MCP** — Gmail, Calendar, GitHub and more via your own OAuth. One at a time, read-only first. See [docs/GCP-MCP.md](docs/GCP-MCP.md).
- **Morning brief** — calendar + inbox (drafts only, never sends) + top-3 priorities.
- **Face Lock** — experimental local face-profile lock, or PIN (SHA-256 hash).
- **Learn Mode** — say "learn invoice", do the workflow once, say "stop learning". Auron records it, turns it into a skill, and replays it later with new data — stopping before risky clicks for your approval.
- **Plugins** — one Python file per feature in `plugins/`, auto-loaded. See [docs/PLUGINS.md](docs/PLUGINS.md).

## Safety

- Draft first for externals; approval required for shutdown/restart/delete/send/post/pay.
- OTP/card/key/token values are redacted from replies.
- Secrets belong in user env vars only — never commit them. See [SECURITY.md](SECURITY.md).

> Reimplemented from scratch — inspired by Cindy Zhu's JARVIS tutorial, Mark LVIII, Jarvis Desktop, and OpenUltron. Not a fork.

## License

MIT — see [LICENSE](LICENSE).
