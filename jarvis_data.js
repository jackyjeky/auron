// Data HUD JARVIS OVERKILL — nilai contoh/aman untuk repo publik.
// Isi dengan data aslimu di mesin lokal; file ini juga yang dibaca dashboard.
window.JARVIS_DATA = {
  owner: "Jack",
  greeting: "Selamat pagi, Jack. Ini brief pagimu.",
  language: "id-ID",

  connectors: [
    { name: "OpenCode (otak)", online: true, note: "CLI terdeteksi — opencode run --standalone" },
    { name: "Gmail (Google resmi)", online: true, note: "Terhubung — OAuth client sendiri (env var)" },
    { name: "Calendar (Google resmi)", online: true, note: "Terhubung — OAuth client sendiri (env var)" },
    { name: "Notion MCP", online: false, note: "Ada di opencode.json, masih disabled" },
    { name: "Metricool MCP", online: false, note: "Ada di opencode.json, masih disabled" },
    { name: "RevenueCat MCP", online: false, note: "Ada di opencode.json, masih disabled" },
    { name: "GitHub MCP (Tom)", online: false, note: "Ada di opencode.json, masih disabled" },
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
    { label: "MCP aktif", value: "2 / 16" },
  ],

  chip: "Gmail + Calendar online — window control aktif — naikkan satu MCP lagi sesuai proyek",

  ticker: "JARVIS OVERKILL siap • Mode draft-only • Tidak ada email terkirim tanpa izin • Ubah data di jarvis_data.js • ",

  brief: [
    "Selamat pagi, Jack.",
    "Kalender dan inbox terhubung lewat MCP resmi Google, jadi brief ini memakai data aslimu.",
    "Tiga hal yang perlu kamu putuskan: kasih proyek pertama, aktifkan MCP yang dibutuhkan proyek itu, lalu tes read-only satu kali.",
    "Satu hal yang perlu diketahui: dashboard saja tanpa connector yang terverifikasi hanyalah screensaver — sekarang Gmail dan Calendar sudah terverifikasi.",
    "Apa yang mau kamu kerjakan pertama?",
  ],

  activity: [
    "jarvis_data.js dimuat",
    "OpenCode terdeteksi sebagai otak (opencode run --standalone)",
    "Gmail MCP: online — inbox terbaca (tes 11 Des 2026)",
    "Calendar MCP: online — agenda terbaca (tes 11 Des 2026)",
    "Notion MCP: offline — disabled di opencode.json",
    "Metricool MCP: offline — disabled di opencode.json",
    "GitHub MCP: offline — disabled di opencode.json",
    "Menunggu brief / perintah suara…",
  ],

  priorities: [
    "Kasih proyek pertama (nama + tujuan + lokasi file), Jarvis yang buat konteksnya",
    "Aktifkan MCP sesuai kebutuhan proyek itu di opencode.json, login, tes read-only",
    "Lanjut kerjakan tugasnya — prioritas ditentukan per proyek, bukan dikunci dari awal",
  ],
};
