// Data HUD JARVIS OVERKILL — nilai contoh/aman untuk repo publik.
// Isi dengan data aslimu di mesin lokal; file ini juga yang dibaca dashboard.
window.JARVIS_DATA = {
  owner: "Jack",
  greeting: "Welcome back, Jack. Here's your brief.",
  language: "en-US",
  modeLabel: "READY MODE · ENGLISH DEFAULT",

  connectors: [
    { name: "OpenCode (otak)", online: true, note: "CLI terdeteksi — opencode run --standalone" },
    { name: "Gmail (Google resmi)", online: true, note: "Terhubung — OAuth client sendiri (env var)" },
    { name: "Calendar (Google resmi)", online: true, note: "Terhubung — OAuth client sendiri (env var)" },
    { name: "Notion MCP", online: false, note: "Ada di opencode.json, masih disabled" },
    { name: "Metricool MCP", online: false, note: "Ada di opencode.json, masih disabled" },
    { name: "RevenueCat MCP", online: false, note: "Ada di opencode.json, masih disabled" },
    { name: "GitHub MCP (Tom)", online: true, note: "Connected — token from gh auth (env var)" },
    { name: "Buffer MCP", online: false, note: "Ada di opencode.json, masih disabled" },
    { name: "Meta Ads MCP", online: false, note: "Ada di opencode.json, masih disabled — verifikasi host di Meta" },
    { name: "Fish Audio MCP", online: false, note: "Ada di opencode.json, masih disabled — butuh FISH_API_KEY" },
  ],

  stats: [
    { label: "Fokus hari ini", value: 0, display: "—" },
    { label: "Inbox belum dibalas", value: 0, display: "—" },
    { label: "Deadline minggu ini", value: 0, display: "—" },
  ],

  headline: [
    { label: "Mode", value: "Siap proyek apa pun" },
    { label: "Brief terakhir", value: "Belum jalan" },
    { label: "MCP aktif", value: "3 / 16" },
  ],

  chip: "Gmail + Calendar online — window control active — enable one more MCP per project",

  ticker: "JARVIS OVERKILL siap • Mode draft-only • Tidak ada email terkirim tanpa izin • Ubah data di jarvis_data.js • ",

  brief: [
    "Good morning, Jack.",
    "Calendar and inbox are connected through Google's official MCP, so this brief uses your real data.",
    "Three things to decide: give me a first project, enable the MCP it needs, then run one read-only test.",
    "One thing to know: a dashboard without verified connectors is just a screensaver — Gmail and Calendar are verified now.",
    "What should I handle first?",
  ],

  activity: [
    "jarvis_data.js dimuat",
    "OpenCode terdeteksi sebagai otak (opencode run --standalone)",
    "Gmail MCP: online — inbox terbaca (tes 11 Des 2026)",
    "Calendar MCP: online — agenda terbaca (tes 11 Des 2026)",
    "Notion MCP: offline — disabled di opencode.json",
    "Metricool MCP: offline — disabled di opencode.json",
    "GitHub MCP: online — repos readable (token from gh auth)",
    "Menunggu brief / perintah suara…",
  ],

  priorities: [
    "Kasih proyek pertama (nama + tujuan + lokasi file), Jarvis yang buat konteksnya",
    "Aktifkan MCP sesuai kebutuhan proyek itu di opencode.json, login, tes read-only",
    "Lanjut kerjakan tugasnya — prioritas ditentukan per proyek, bukan dikunci dari awal",
  ],
};
