// AURON HUD data — public-safe example values.
// Replace with your local values; dashboard.html loads this file first,
// then falls back to jarvis_data.js for compatibility.
window.AURON_DATA = {
  owner: "there",
  greeting: "Welcome back. Here's your brief.",
  language: "en-US",
  modeLabel: "READY MODE · ENGLISH DEFAULT",

  connectors: [
    { name: "AURON Brain (OpenCode)", online: true, note: "Detected — opencode run --standalone" },
    { name: "Gmail (official Google)", online: false, note: "Not configured — see docs/GCP-MCP.md" },
    { name: "Calendar (official Google)", online: false, note: "Not configured — see docs/GCP-MCP.md" },
    { name: "GitHub MCP (Tom)", online: false, note: "Not configured — set GITHUB_PERSONAL_ACCESS_TOKEN" },
    { name: "Fish Audio", online: false, note: "Status follows your VOICE panel" },
  ],

  stats: [
    { label: "Focus today", value: 0, display: "—" },
    { label: "Unanswered inbox", value: 0, display: "—" },
    { label: "Deadlines this week", value: 0, display: "—" },
  ],

  headline: [
    { label: "Mode", value: "Ready for any project" },
    { label: "Last brief", value: "Not run yet" },
    { label: "Active MCPs", value: "—" },
  ],

  chip: "Connect Gmail + Calendar, verify read-only, then work from the HUD",

  ticker: "AURON ready • Draft-only mode • Nothing is sent without permission • Edit auron_data.js • ",

  brief: [
    "Good morning.",
    "Morning brief example: connect Gmail and Calendar to see your real day here.",
    "Top three: decide your first task, enable only the MCP it needs, then run one read-only check.",
    "One thing to know: a dashboard without verified connectors is just a screensaver.",
    "What should I handle first?",
  ],

  activity: [
    "auron_data.js loaded",
    "OpenCode detected as brain (opencode run --standalone)",
    "Gmail MCP: not configured",
    "Calendar MCP: not configured",
    "GitHub MCP: not configured",
    "Waiting for a brief / voice command…",
  ],

  priorities: [
    "Provide a first project (name + goal + file location) for Auron to build context",
    "Enable the MCP that project needs in opencode.json, sign in, run a read-only test",
    "Do the work — priorities are set per project, never locked upfront",
  ],
};

// Compatibility alias for older local copies.
window.JARVIS_DATA = window.AURON_DATA;
