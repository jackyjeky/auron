# Google MCP setup (once, ~5 min)

AURON uses Google's official remote MCP servers (`https://<service>mcp.googleapis.com/mcp/v1`) with **your own OAuth client**. Secrets live only in user env vars.

1. Create a personal OAuth client (Desktop app; tick *"Use this client for an AI-powered agent"*):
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
   (`--standalone` matters on Windows: a long-running service may read stale env.)
4. Test **read-only** first, compare against the real mailbox/calendar, then mark the connector online in your local HUD data.

Other optional MCP servers can be added per project; keep the default catalog minimal. Official docs: https://developers.google.com/workspace/guides/configure-mcp-servers
