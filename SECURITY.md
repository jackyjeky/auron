# Security

AURON binds to `127.0.0.1` only. Treat the HUD and local state files as private machine data.

- Never commit API keys, OAuth secrets, tokens, `.env` files, screenshots with private content, or credential stores.
- Redact secrets, OTPs, emails, paths, and tokens from logs/screenshots before sharing.
- Risky actions (send/post/pay/delete/shutdown/restart) require explicit approval; timeout means deny.
- Report vulnerabilities privately to the repository owner instead of opening a public issue with exploit details.
