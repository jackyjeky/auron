"""Plugin contoh JARVIS OVERKILL — salin file ini, ganti isinya, restart server.

Plugin adalah modul Python satu file di folder plugins/. Saat server nyala,
semua *.py di-load; fungsi `handle(text, jarvis)` dipanggil untuk setiap
perintah /ask yang tidak tertangkap jalur deterministik/agent lebih dulu
(urutan: window → instant → buka → task → plugin → agent OpenCode).

`jarvis` menyediakan helper aman: run_ps(), launch(), redact(), log_undo().
Return string = balasan ke user. Return None = teruskan ke agent.
"""


def handle(text, jarvis):
    low = text.strip().lower()
    if low in ("halo plugin", "plugin halo", "tes plugin"):
        return "Plugin hello aktif — sistem plugin JARVIS OVERKILL jalan."
    return None
