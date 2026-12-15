// Data HUD JARVIS OVERKILL — nilai contoh/aman untuk repo publik.
// Isi dengan data aslimu di mesin lokal; file ini juga yang dibaca dashboard.
window.JARVIS_DATA = {
  owner: "Jack",
  greeting: "Welcome back, Jack. Here's your brief.",
  language: "en-US",
  modeLabel: "READY MODE · ENGLISH DEFAULT",

  connectors: [
    { name: "AURON Brain (OpenCode)", online: true, note: "Detected — opencode run --standalone" },
    { name: "Gmail (official Google)", online: true, note: "Connected — your own OAuth client (env var)" },
    { name: "Calendar (official Google)", online: true, note: "Connected — your own OAuth client (env var)" },
    { name: "GitHub MCP (Tom)", online: true, note: "Connected — token from gh auth (env var)" },
    { name: "Fish Audio", online: false, note: "Status follows your VOICE panel — Fish voice ready when configured" },
    { name: "Notion MCP", online: false, note: "In opencode.json, still disabled" },
    { name: "Metricool MCP", online: false, note: "In opencode.json, still disabled" },
    { name: "RevenueCat MCP", online: false, note: "In opencode.json, still disabled" },
    { name: "Buffer MCP", online: false, note: "In opencode.json, still disabled" },
    { name: "Meta Ads MCP", online: false, note: "In opencode.json, still disabled — verify host in Meta" },
  ],

  stats: [
    { label: "Focus today", value: 0, display: "—" },
    { label: "Unanswered inbox", value: 0, display: "—" },
    { label: "Deadlines this week", value: 0, display: "—" },
  ],

  headline: [
    { label: "Mode", value: "Ready for any project" },
    { label: "Last brief", value: "Not run yet" },
    { label: "Active MCPs", value: "3 / 16" },
  ],

  chip: "Gmail + Calendar online — window control active — enable one more MCP per project",

  ticker: "AURON ready • Draft-only mode • Nothing is sent without permission • Edit jarvis_data.js • ",

  brief: [
    "Good morning, Jack.",
    "Calendar and inbox are connected through Google's official MCP, so this brief uses your real data.",
    "Three things to decide: give me a first project, enable the MCP it needs, then run one read-only test.",
    "One thing to know: a dashboard without verified connectors is just a screensaver — Gmail and Calendar are verified now.",
    "What should I handle first?",
  ],

  activity: [
    "jarvis_data.js loaded",
    "OpenCode detected as brain (opencode run --standalone)",
    "Gmail MCP: online — inbox readable (tested 11 Dec 2026)",
    "Calendar MCP: online — agenda readable (tested 11 Dec 2026)",
    "GitHub MCP: online — repos readable (token from gh auth)",
    "Notion MCP: offline — disabled in opencode.json",
    "Metricool MCP: offline — disabled in opencode.json",
    "Waiting for a brief / voice command…",
  ],

  priorities: [
    "Give me a first project (name + goal + file location) — Auron builds its context",
    "Enable the MCP that project needs in opencode.json, sign in, run a read-only test",
    "Do the work — priorities are set per project, never locked upfront",
  ],
};
