"""AURON — server lokal (Python stdlib saja).

Jalankan:  python server.py   (atau .\start.ps1)
Lalu buka: http://localhost:8765  (di Chrome untuk voice)

Endpoint:
  GET  /                  -> dashboard.html (Voice Core HUD)
  GET  /health            -> {ok, brain, model}
  GET  /stats             -> CPU/mem/disk/uptime/processes untuk gauge HUD
  GET  /weather           -> cuaca Open-Meteo (tanpa API key)
  GET  /windows           -> daftar window terbuka (terverifikasi, via window_ctl.ps1)
  GET  /connectors        -> status MCP asli (enabled/disabled + env ada/tidak, tanpa nilai)
  GET  /tasks             -> daftar background tasks
  POST /tasks {text}      -> buat background task (dijalankan agent, hasil di /tasks)
  GET  /routines          -> daftar routine terjadwal
  POST /routines {name, at|every_minutes, text, enabled}
  GET  /scenes            -> daftar Window Scenes (preset tata letak window)
  POST /scenes/run {name} -> jalankan scene (snap/minimise/volume, terverifikasi per item)
  GET  /approvals         -> antrean approval pending (+ kedaluwarsa)
  POST /approvals         -> buat permintaan approval (dari agent/plugin/manusia)
  POST /approvals/{id}    -> {decision: approve|deny, scope?} — timeout = deny
  GET  /learn/status      -> status sesi Learn Mode
  GET  /learn/skills      -> skill terpelajar
  GET  /plugins harga     -> plugin ter-load
  GET  /screenshot/latest -> screenshot terakhir
  POST /tts {text,...}    -> audio Fish (503 bila belum dikonfigurasi)
  GET  /voice_status      -> status konfigurasi Fish (boolean saja)
  POST /ask {text}        -> perintah user. Urutan:
      1) perintah deterministik lokal (window control, scenes, buka app/folder/file/URL,
         volume/brightness/media/lock/screenshot/clipboard/jam/tanggal, undo, learn)
      2) agent OpenCode (standalone, JSON) untuk sisanya — kerjakan sampai
         selesai + verifikasi; balasan intent-only dipaksa eksekusi ulang sekali.
      Semua balasan teks melewati redact_secrets().

Tidak ada endpoint yang bisa mengirim email / memposting / membayar /
menghapus permanen. Aksi berisiko masuk Approval Center (approve/deny +
kedaluwarsa; tanpa jawaban = deny).
Model: env AURON_MODEL (legacy JARVIS_MODEL also accepted; default opencode/muse-ember-1.1-free; Groq global
ditolak karena limit TPM organisasinya lebih kecil dari 1 request agent).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request as _urlopen_mod
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _env_first(*names, default=""):
    for n in names:
        v = os.environ.get(n)
        if v:
            return v
    return default


PORT = int(_env_first("AURON_PORT", "JARVIS_PORT", default="8765"))
BRAIN = _env_first("AURON_BRAIN", "JARVIS_BRAIN", default="auto").lower()
MODEL = _env_first("AURON_MODEL", "JARVIS_MODEL", default="opencode/muse-ember-1.1-free")
TIMEOUT = 280
UNDO_LOG = ROOT / "undo.jsonl"
TASKS_DIR = ROOT / "tasks"
ROUTINES_FILE = ROOT / "routines.json"
APPROVALS_FILE = ROOT / "approvals.json"
SCENES_FILE = ROOT / "scenes.json"
AUDIT_LOG = ROOT / "audit.jsonl"
CONNECTORS_CACHE = {"ts": 0, "data": None}

# --- env var user (hasil `setx`) dari registry bila belum ada di proses ini ---
try:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as _key:
        for _var in ("GOOGLE_MCP_CLIENT_ID", "GOOGLE_MCP_CLIENT_SECRET",
                     "GITHUB_PERSONAL_ACCESS_TOKEN", "FISH_API_KEY", "FISH_REF_ID",
                     "AURON_MODEL", "AURON_PORT", "AURON_BRAIN",
                     "JARVIS_MODEL", "JARVIS_PORT", "JARVIS_BRAIN"):
            if not os.environ.get(_var):
                try:
                    _val, _ = winreg.QueryValueEx(_key, _var)
                    if _val:
                        os.environ[_var] = _val
                except FileNotFoundError:
                    pass
except Exception:
    pass

MODEL = _env_first("AURON_MODEL", "JARVIS_MODEL", default=MODEL)
PORT = int(_env_first("AURON_PORT", "JARVIS_PORT", default=str(PORT)))
BRAIN = _env_first("AURON_BRAIN", "JARVIS_BRAIN", default=BRAIN).lower()
TASKS_DIR.mkdir(exist_ok=True)

FISH_API_KEY = ""
FISH_REF_ID = ""
FISH_MODEL = "s2.1-pro-free"


def _read_user_env():
    global FISH_API_KEY, FISH_REF_ID, FISH_MODEL
    try:
        env = dict(os.environ)
    except Exception:
        env = {}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            for n in ("FISH_API_KEY", "FISH_REF_ID", "FISH_MODEL"):
                try:
                    env[n] = winreg.QueryValueEx(k, n)[0]
                except FileNotFoundError:
                    pass
    except Exception:
        pass
    FISH_API_KEY = (env.get("FISH_API_KEY") or "").strip()
    FISH_REF_ID = (env.get("FISH_REF_ID") or "").strip()
    FISH_MODEL = (env.get("FISH_MODEL") or FISH_MODEL or "s2.1-pro-free").strip()


SYSTEM_PROMPT = (
    "You are AURON, the user's all-powerful agent in OpenCode (read this project's AGENTS.md for the full rules). "
    "Carry out the command below TO COMPLETION with tools (shell/read/write/edit/web/enabled MCP), "
    "then verify the result by reading the output/file, then report only the final result briefly in ENGLISH "
    "(always English, even if the user wrote in Indonesian — your voice is English). "
    "NEVER stop at intent ('I'll run it...') without a tool call in the same run — that counts as failure. "
    "No introductions, no AGENTS.md summaries, no clarifying questions when the command is clear. "
    "Forbidden without explicit user approval: sending email, posting, paying/ad spend, permanent delete, shutdown/restart. "
    "If you cannot, state the reason in 1 sentence plus what is missing (login/path/etc.)."
)


# --------------------------------------------------------------------------
# Util umum
# --------------------------------------------------------------------------

def _run(cmd, timeout=60, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          cwd=cwd or ROOT, encoding="utf-8", errors="replace")


def _ps(script):
    return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script]


def log_undo(entry):
    try:
        with open(UNDO_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({**entry, "ts": datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"[jarvis] undo log gagal: {e}", file=sys.stderr)


def read_undo():
    try:
        lines = UNDO_LOG.read_text(encoding="utf-8").strip().splitlines()
        return [json.loads(x) for x in lines if x.strip()]
    except Exception:
        return []


# --------------------------------------------------------------------------
# Redaction (dari OpenUltron): sensor OTP/kartu/key/token dari balasan
# --------------------------------------------------------------------------

_REDACT_RULES = [
    (re.compile(r"(?i)\b(otp|one[- ]time password|kode verifikasi|kode otp|verification code)\b[^\d]{0,30}(\d{4,8})"),
     r"\1 [DIREDAKSI]"),
    (re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b"), "[KARTU DIREDAKSI]"),          # kartu kredit
    (re.compile(r"\bsk-(?:or-|ant-|live-)?[A-Za-z0-9_\-]{16,}\b"), "[KEY DIREDAKSI]"),
    (re.compile(r"\bnvapi-[A-Za-z0-9_\-]{8,}\b"), "[KEY DIREDAKSI]"),
    (re.compile(r"\bGOCSPX-[A-Za-z0-9_\-]{8,}\b"), "[SECRET DIREDAKSI]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[TOKEN DIREDAKSI]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"), "[TOKEN DIREDAKSI]"),
    (re.compile(r"(?i)\b(password|passwd|kata sandi|secret|api[_-]?key|access[_-]?token|client_secret)\s*[:=]\s*\S+"),
     r"\1=[DIREDAKSI]"),
    (re.compile(r"\b\d{6}\b(?=\s*(?:adalah|is|:|One Time Password|OTP))", re.I), "[OTP DIREDAKSI]"),
]


def redact_secrets(text):
    if not text:
        return text
    out = text
    for pat, rep in _REDACT_RULES:
        out = pat.sub(rep, out)
    return out


# --------------------------------------------------------------------------
# OpenCode invocation (exe asli, bukan shim .cmd)
# --------------------------------------------------------------------------

def opencode_exe():
    found = shutil.which("opencode")
    candidates = []
    if found:
        candidates.append(Path(found).resolve().parent / "node_modules" / "@opencode" / "cli" / "bin" / "opencode.exe")
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(Path(appdata) / "npm" / "node_modules" / "@opencode" / "cli" / "bin" / "opencode.exe")
    for c in candidates:
        if c.is_file():
            return str(c)
    return found


def opencode_command(args):
    exe = opencode_exe()
    if not exe:
        return None
    lower = exe.lower()
    if lower.endswith((".cmd", ".bat")):
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", exe, *args]
    if lower.endswith(".ps1"):
        return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", exe, *args]
    return [exe, *args]


def pick_brain():
    if BRAIN == "echo":
        return "echo"
    return "opencode" if opencode_exe() else "echo"


def extract_final_text(stdout):
    """Ambil teks jawaban final dari `opencode run --format json` (pesan terakhir)."""
    by_msg, order = {}, []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("type") != "text":
            continue
        part = ev.get("part") or {}
        txt = part.get("text") or ""
        if not txt.strip():
            continue
        mid = part.get("messageID") or ev.get("sessionID") or "x"
        if mid not in by_msg:
            by_msg[mid] = []
            order.append(mid)
        by_msg[mid].append(txt)
    if not order:
        return ""
    return "".join(by_msg[order[-1]]).strip()


_INTENT_RE = re.compile(
    r"(akan|bakal|siap|langsung).{0,60}(jalankan|buka|kerjakan|buatkan|eksekusi|proses)"
    r"|\b(aku|saya|ku)\s+(jalankan|kerjakan|buatkan)\b", re.S | re.I)


def is_intent_only(reply):
    t = (reply or "").lower()
    if not t:
        return False
    if any(w in t for w in ("sudah", "berhasil", "selesai", "terverifikasi", "dibuat", "kubuka")):
        return False
    return bool(_INTENT_RE.search(t))


def run_opencode(prompt):
    args = ["run", "--standalone", "--format", "json"]
    if MODEL:
        args += ["--model", MODEL]
    args.append(prompt)
    cmd = opencode_command(args)
    if cmd is None:
        return "Maaf, perintah opencode tidak ditemukan di PATH.", True
    try:
        out = _run(cmd, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"Maaf, otak timeout setelah {TIMEOUT} detik. Coba lagi dengan tugas lebih kecil.", True
    except FileNotFoundError as e:
        print(f"[jarvis] FileNotFound: {e} cmd0={cmd[0]!r} exe={opencode_exe()!r}", file=sys.stderr)
        return "Maaf, perintah opencode tidak ditemukan di PATH.", True
    reply = extract_final_text(out.stdout or "")
    if not reply and out.returncode == 0:
        raw = (out.stdout or "").strip()
        reply = raw if raw and not raw.startswith("{") else ""
    if out.returncode != 0 or not reply:
        err = re.sub(r"\x1b\[[0-9;]*m", "", ((out.stderr or reply or "tidak ada output").strip().splitlines() or ["error"])[-1][:300])
        return f"Maaf, otak (opencode) gagal jalan: {err}", True
    return reply, False


# --------------------------------------------------------------------------
# Window control (port dari Mark LVIII): aksi per nama app + verifikasi
# --------------------------------------------------------------------------

def run_window_ctl(action, app=""):
    script = ROOT / "window_ctl.ps1"
    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
           "-File", str(script), "-Action", action]
    if app:
        cmd += ["-AppName", app]
    try:
        out = _run(cmd, timeout=45)
    except Exception as e:
        print(f"[jarvis] window_ctl gagal: {e}", file=sys.stderr)
        return None
    for line in reversed((out.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except Exception:
                continue
    print(f"[jarvis] window_ctl output tak terbaca: {(out.stdout or '')[:160]!r}", file=sys.stderr)
    return None


def try_window_command(text):
    t = text.strip()
    low = t.lower()
    if re.search(r"\b(daftar|list|lihat|tampilkan|show)\b.{0,30}\b(window|jendela|aplikasi|app)\b", low) \
            or "window apa" in low or "jendela apa" in low or "aplikasi apa" in low \
            or "what windows" in low or "open windows" in low:
        r = run_window_ctl("list")
        if not r or "windows" not in r:
            return "Failed to read the window list."
        wins = r["windows"] or []
        if not wins:
            return "No windows are open."
        return "Open windows: " + "; ".join(f"{w['process']} — {w['title']}" for w in wins[:15]) + "."
    action = None
    if re.search(r"\bsnap\b", low) or (re.search(r"\b(geser|pindah|letakkan|taruh)\b", low) and ("kiri" in low or "kanan" in low)):
        action = "snapLeft" if "kiri" in low else ("snapRight" if "kanan" in low else None)
    elif re.search(r"\b(minimis|minimise|minimize|minimalkan|kecilkan)\b", low):
        action = "minimize"
    elif re.search(r"\b(maksimis|maximise|maximize|maksimalkan|perbesar|fullscreen|full screen)\b", low):
        action = "maximize"
    elif re.search(r"\b(pulihkan|restore)\b", low):
        action = "restore"
    elif re.search(r"\b(fokuskan|fokus|focus|bawa ke depan|tampilkan di depan)\b", low):
        action = "focus"
    if not action:
        return None
    app = re.sub(r"\b(snap|geser|pindah|letakkan|taruh|minimiskan|minimise|minimize|minimalkan|kecilkan|"
                 r"maksimalkan|maximise|maximize|perbesar|fullscreen|full screen|pulihkan|restore|kembalikan|"
                 r"fokuskan|fokus|focus)\b", "", t, flags=re.I)
    app = re.sub(r"\bke\s+(kiri|kanan)\b", "", app, flags=re.I)
    app = re.sub(r"\b(kiri|kanan)\b", "", app, flags=re.I)
    app = app.strip(" .!?")
    app = re.sub(r"^(tolong|please|window|jendela|aplikasi|app)\s+", "", app, flags=re.I)
    app = re.sub(r"\s+(window|jendela|aplikasi|app)$", "", app.strip(), flags=re.I).strip(" .!?")
    labels = {"minimize": "minimized", "maximize": "maximized", "restore": "restored",
              "snapLeft": "snapped left", "snapRight": "snapped right", "focus": "focused"}
    r = run_window_ctl(action, app)
    if r is None:
        return "Failed to run the window control."
    name = r.get("app") or app or "window"
    if r.get("ok"):
        return f"Done: {name} {labels[action]} (verified — {r.get('detail', '')})."
    if r.get("detail"):
        return f"Not verified yet: {name} {labels[action]} — read-back: {r['detail']}."
    return f"Not done: {r.get('message') or 'action not verified'}."


# --------------------------------------------------------------------------
# Buka app/folder/file/URL (deterministik)
# --------------------------------------------------------------------------

def _launch_resolved(p):
    p = Path(p)
    suf = p.suffix.lower()
    if suf in (".cmd", ".bat"):
        subprocess.Popen([os.environ.get("COMSPEC", "cmd.exe"), "/c", str(p)])
    elif suf == ".ps1":
        subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(p)])
    elif suf == ".lnk":
        os.startfile(str(p))
    else:
        subprocess.Popen([str(p)])


def find_app(target):
    key = target.strip().lower()
    if not key:
        return None
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs",
    ]
    prio = {".lnk": 0, ".exe": 1, ".cmd": 2, ".bat": 2, ".ps1": 3}
    exact, contains = [], []
    for root in roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            depth = len(Path(dirpath).relative_to(root).parts)
            if depth > 2:
                dirnames[:] = []
                continue
            for name in filenames:
                p = Path(dirpath) / name
                if p.suffix.lower() not in prio:
                    continue
                stem = p.stem.lower()
                if stem == key:
                    exact.append((prio[p.suffix.lower()], depth, str(p)))
                elif key in stem:
                    contains.append((prio[p.suffix.lower()], depth, str(p)))
    for pool in (exact, contains):
        if pool:
            pool.sort()
            return Path(pool[0][2])
    exe = shutil.which(key) or shutil.which(key + ".exe")
    return Path(exe) if exe else None


def try_local_open(text):
    t = text.strip()
    open_explorer = lambda: subprocess.Popen(["explorer.exe"], cwd=ROOT)
    if re.search(r"\b(explorer|file explorer|penjelajah file)\b", t, re.I) and \
            re.search(r"\b(buka|bukakan|open|jalankan|tampilkan|launch|show)\b", t, re.I):
        try:
            open_explorer()
            return "Opened."
        except Exception as e:
            print(f"[jarvis] failed to open explorer: {e}", file=sys.stderr)
            return "Couldn't open Explorer."
    m = re.match(r"^(?:buka|bukakan|open|jalankan|tampilkan)\s+(?:folder\s+|file\s+|direktori\s+)?(.+)$", t, re.I)
    if not m:
        return None
    target = m.group(1).strip().strip("\"'")
    if target.lower() in ("file", "folder", "direktori", "explorer", "file explorer"):
        try:
            open_explorer()
            return "Opened."
        except Exception:
            return "Couldn't open Explorer."
    if target.lower().startswith(("http://", "https://", "www.")):
        url = target if ":" in target else "https://" + target
        try:
            os.startfile(url)
            return "Opened."
        except Exception as e:
            print(f"[jarvis] failed to open URL: {e}", file=sys.stderr)
            return "Couldn't open the URL."
    p = Path(target).expanduser()
    candidates = [p] if p.is_absolute() else [ROOT / p, Path.cwd() / p]
    for c in candidates:
        if c.exists():
            try:
                if c.is_dir():
                    subprocess.Popen(["explorer.exe", str(c)])
                else:
                    os.startfile(str(c))
            except Exception as e:
                print(f"[jarvis] failed to open {c}: {e}", file=sys.stderr)
                return f"Couldn't open: {c.name}"
            return f"Opened: {c.name}"
    folder_aliases = {
        "dokumen": "Documents", "documents": "Documents",
        "unduhan": "Downloads", "downloads": "Downloads",
        "desktop": "Desktop",
        "gambar": "Pictures", "pictures": "Pictures", "foto": "Pictures",
        "musik": "Music", "music": "Music",
        "video": "Videos", "videos": "Videos",
        "beranda": "", "home": "",
    }
    key = target.strip().lower()
    if key in folder_aliases:
        folder = Path.home() / folder_aliases[key] if folder_aliases[key] else Path.home()
        if folder.is_dir():
            subprocess.Popen(["explorer.exe", str(folder)])
            return f"Opened: {folder.name or 'Home'}"
    app = find_app(target)
    if app is not None:
        try:
            _launch_resolved(app)
            return f"Opened: {app.stem}"
        except Exception as e:
            print(f"[jarvis] failed to open app {app}: {e}", file=sys.stderr)
            return f"Couldn't open the app: {target}"
    if " " not in target or any(ch in target for ch in "\\/") or "." in Path(target).name:
        return f"'{target}' wasn't found as an app/folder on this PC — check the spelling or give the path."
    return None


# --------------------------------------------------------------------------
# Instant local actions (port dari OpenUltron): jam/volume/brightness/media/
# lock/screenshot/clipboard — tanpa model, diverifikasi baca-balik bila bisa
# --------------------------------------------------------------------------

_VOL_PS = """
using System; using System.Runtime.InteropServices;
[Guid("870A36E1-9377-4A4C-B51D-387A0A0C95A6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator {
  int EnumAudioEndpoints(int flow, int stateMask, out IntPtr devices);
  int GetDefaultAudioEndpoint(int dataFlow, int role, out IntPtr device);
  int GetDevice(string id, out IntPtr device);
  int RegisterEndpointNotificationCallback(IntPtr client);
  int UnregisterEndpointNotificationCallback(IntPtr client);
}
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume {
  int RegisterControlChangeNotify(IntPtr n);
  int UnregisterControlChangeNotify(IntPtr n);
  int GetChannelCount(out uint c);
  int SetMasterVolumeLevel(float v, Guid g);
  int SetMasterVolumeLevelScalar(float v, Guid g);
  int GetMasterVolumeLevel(out float v);
  int GetMasterVolumeLevelScalar(out float v);
}
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumeratorComObj {}
public static class Vol {
 static IAudioEndpointVolume Ep() {
   var en=(IMMDeviceEnumerator)(object)new MMDeviceEnumeratorComObj();
   IntPtr dev; int hr=en.GetDefaultAudioEndpoint(0,0,out dev);
   if(hr!=0) throw new COMException("GetDefaultAudioEndpoint hr="+hr);
   return (IAudioEndpointVolume)Marshal.GetObjectForIUnknown(dev);
 }
 public static float Get() { float v; Ep().GetMasterVolumeLevelScalar(out v); return v; }
 public static void Set(float v) { Ep().SetMasterVolumeLevelScalar(v, Guid.Empty); }
}
"""


def _vol_ps_call(tail):
    script = ("$code = @'\n" + _VOL_PS + "'@\n"
              "Add-Type -TypeDefinition $code -Language CSharp\n" + tail)
    out = _run(_ps(script), timeout=30)
    return float((out.stdout or "").strip() or 0) * 100


def _vol_get():
    try:
        return _vol_ps_call("[Vol]::Get()")
    except Exception:
        return None


def _vol_set(pct):
    pct = max(0, min(100, pct))
    try:
        prior = _vol_get()
        out = _vol_ps_call(f"[Vol]::Set({pct/100.0}); [Vol]::Get()")
        # Endpoint default di beberapa PC nempel di 0 (driver/OEM). Kalau setter
        # tidak mengubah apa pun, kembalikan ke parkir awal dan lapor apa adanya.
        if prior is not None and abs((out or 0) - prior) > 0.5 and abs((out or 0) - pct) > 2:
            try:
                _vol_ps_call(f"[Vol]::Set({prior/100.0})")
            except Exception:
                pass
            return out
        return out
    except Exception:
        return None


def try_instant_action(text):
    t = text.strip()
    low = t.lower()
    now = datetime.now()

    if re.search(r"\b(jam berapa|pukul berapa|sekarang jam|waktu sekarang|what time|current time)\b", low):
        return f"It's {now:%H:%M:%S} on {now:%A, %d %B %Y}."
    if re.search(r"\btanggal (hari ini|berapa|sekarang)\b|\b(today'?s date|what date|what day)\b", low):
        return f"Today is {now:%A, %d %B %Y}."

    m = re.search(r"volume.{0,20}?(naik|turun|tambah|kurang|up|down)\s*(?:sebesar\s*)?(\d{1,3})?\s*%?", low) or \
        re.search(r"(naik|turun|tambah|kurang|up|down).{0,20}?volume\s*(?:sebesar\s*)?(\d{1,3})?\s*%?", low)
    setm = re.search(r"(?:volume|suara).{0,20}?(?:jadi|ke|pada|set|atur)\s*(\d{1,3})\s*%?", low) or \
           re.search(r"(?:set|atur).{0,20}?(?:volume|suara).{0,10}?(\d{1,3})\s*%?", low)
    if setm and ("volume" in low or "suara" in low):
        cur = _vol_get()
        if cur is None:
            return "Volume isn't readable on this PC (audio endpoint unavailable)."
        target = int(setm.group(1))
        got = _vol_set(target)
        if got is None:
            return f"Volume unchanged (was {int(cur)}%, target {target}%) — the setter failed on this PC."
        if abs(got - target) <= 2:
            return f"Volume set to {target}% — verified at {int(got)}%."
        return f"Volume has NOT reached the target: was {int(cur)}%, still {int(got)}% (target {target}%) — this PC's audio endpoint won't budge."
    if m and ("volume" in low or "suara" in low):
        cur = _vol_get()
        if cur is None:
            return "Volume tidak terbaca di PC ini (endpoint audio tidak tersedia)."
        delta = int(m.group(2)) if m.group(2) else 10
        word = m.group(1)
        target = cur + delta if word in ("naik", "tambah", "up") else cur - delta
        got = _vol_set(int(target))
        if got is None:
            return f"Volume unchanged (was {int(cur)}%) — the setter failed on this PC."
        if abs(got - cur) <= 0.5 and abs(got - target) > 2:
            return f"Volume has NOT changed: was {int(cur)}%, still {int(got)}% (target {int(target)}%) — this PC's audio endpoint won't budge."
        return f"Volume is now {int(got)}% (was {int(cur)}%)."
    if re.search(r"\bvolume berapa\b|\bberapa volume|\bwhat.*volume|\bvolume level\b", low):
        cur = _vol_get()
        return f"Volume is {int(cur)}%." if cur is not None else "Volume isn't readable on this PC."
    if re.search(r"\b(mute|diamkan|senyapkan)\b", low):
        got = _vol_set(0)
        if got is None:
            return "Mute failed."
        chk = _vol_get()
        return f"Muted — verified at {int(chk)}%." if chk is not None else "Muted (unverified)."
    if re.search(r"\bunmute\b|\bhidupkan suara\b", low):
        got = _vol_set(50)
        return f"Sound on, volume {int(got)}%." if got is not None else "Unmute failed."

    if re.search(r"\b(kunci (layar|pc|komputer)|lock (screen|pc|this)|lock now|kunci sekarang)\b", low):
        try:
            _run(_ps("rundll32.exe user32.dll,LockWorkStation"), timeout=20)
            return "Screen locked."
        except Exception:
            return "Couldn't lock the screen."

    if re.search(r"\b(screenshot|tangkapan layar|potret layar|capture layar|ambil gambar layar)\b", low):
        shotdir = ROOT / "screenshots"
        shotdir.mkdir(exist_ok=True)
        out = shotdir / f"shot-{now:%Y%m%d-%H%M%S}.png"
        try:
            _run(_ps(
                "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
                "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
                "$bmp=New-Object System.Drawing.Bitmap($b.Width,$b.Height); "
                "$g=[System.Drawing.Graphics]::FromImage($bmp); "
                "$g.CopyFromScreen($b.X,$b.Y,0,0,$bmp.Size); "
                f"$bmp.Save('{out}'); $g.Dispose(); $bmp.Dispose()"), timeout=30)
            if out.is_file():
                log_undo({"action": "screenshot", "file": str(out)})
                return f"Screenshot saved: {out}."
            return "Couldn't take a screenshot."
        except Exception:
            return "Couldn't take a screenshot."

    if re.search(r"\b(brightness|kecerahan)\b.*\b(naik|turun|tambah|kurang|up|down)\b", low) or \
            re.search(r"\b(naik|turun|tambah|kurang|up|down)\b.*\b(brightness|kecerahan)\b", low):
        dm = re.search(r"(\d{1,3})\s*%?", t)
        delta = int(dm.group(1)) if dm else 20
        up = any(w in low for w in ("naik", "tambah", "up"))
        sign = "+" if up else "-"
        try:
            _run(_ps(f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{delta})" if up
                     else f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{100-delta})"), timeout=30)
            # Verifikasi baca current brightness
            got = _run(_ps("(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness"), timeout=20)
            val = (got.stdout or "").strip()
            return f"Brightness {sign}{delta}% applied — verified at {val}%." if val.isdigit() else f"Brightness {sign}{delta}% applied (unverified)."
        except Exception:
            return "Brightness can't be changed on this PC (WMI unavailable)."

    if re.search(r"\b(clipboard|papan klip|salin|copy).{0,25}\b(isi|apa|konten|teks)\b|\b(isi|konten) clipboard\b", low):
        try:
            out = _run(_ps("Get-Clipboard -Raw"), timeout=20)
            txt = (out.stdout or "").strip()
            if not txt:
                return "Clipboard is empty."
            return "Clipboard contents: " + redact_secrets(txt[:600])
        except Exception:
            return "Couldn't read the clipboard."
    cm = re.match(r"^(?:salin|copy)(?:kan)?\s+(?:ke clipboard\s*)?[:\-]?\s+(.+)$", t, re.I | re.S)
    if cm:
        txt = cm.group(1).strip()
        try:
            _run(_ps(f"Set-Clipboard -Value {json.dumps(txt)}"), timeout=20)
            log_undo({"action": "clipboard_set", "preview": txt[:80]})
            return "Copied to the clipboard."
        except Exception:
            return "Couldn't copy to the clipboard."

    if re.search(r"\b(pause|putar|play|stop|next|prev|berikutnya|sebelumnya|lagu berikutnya)\b.{0,20}\b(musik|lagu|video|spotify|youtube|media)\b", low) or \
            re.search(r"\b(media|musik)\b.{0,20}\b(pause|putar|play|stop|next|prev)\b", low):
        vk = {"pause": "MEDIA_PLAY_PAUSE", "play": "MEDIA_PLAY_PAUSE", "putar": "MEDIA_PLAY_PAUSE",
              "stop": "MEDIA_STOP", "next": "MEDIA_NEXT_TRACK", "prev": "MEDIA_PREV_TRACK",
              "berikutnya": "MEDIA_NEXT_TRACK", "sebelumnya": "MEDIA_PREV_TRACK"}
        word = next((k for k in vk if re.search(rf"\b{k}\b", low)), "pause")
        try:
            _run(_ps(f"$s=New-Object -ComObject WScript.Shell; $s.SendKeys('{{VK_{vk[word]}}}')"), timeout=20)
            return f"Media: {word} sent."
        except Exception:
            return "Media control failed."

    if re.search(r"\b(undo|urungkan|batalkan terakhir|balik(?:kan)?)\b", low):
        hist = [e for e in read_undo() if e.get("action") in ("file_create", "file_move", "file_rename", "clipboard_set", "screenshot")]
        if not hist:
            return "Nothing to undo in the log yet."
        last = hist[-1]
        try:
            if last["action"] == "file_create" and Path(last.get("file", "")).is_file():
                Path(last["file"]).unlink()
                return f"Undone: created file '{last['file']}' deleted."
            if last["action"] in ("file_move", "file_rename") and Path(last.get("to", "")).exists() and last.get("from"):
                shutil.move(last["to"], last["from"])
                return f"Undone: '{last['to']}' moved back to '{last['from']}'."
            if last["action"] == "screenshot" and Path(last.get("file", "")).exists():
                return f"Last screenshot: {last['file']} (not auto-deleted — undo covers created/moved files)."
            return "The last action can't be undone automatically."
        except Exception as e:
            return f"Undo failed: {e}"

    if re.search(r"\bshutdown final\b", low):
        # Gerbang Approval Center: tanpa approval yang sah, tidak dieksekusi.
        approved = any(a.get("status") == "approved" and a.get("kind") == "shutdown"
                       for a in _load_approvals())
        if not approved:
            return "Blocked: no approved shutdown request in the Approval Center. Ask 'shutdown' to create one first."
        try:
            subprocess.Popen(["shutdown", "/s", "/t", "5"])
            _audit("shutdown.executed", "after approval")
            return "Shutdown scheduled in 5 seconds (cancel: shutdown /a)."
        except Exception:
            return "Shutdown failed."
    if re.search(r"\b(iya shutdown|shutdown sekarang|yes shutdown now|shutdown)\b", low) \
            or re.search(r"\b(restart|matikan (pc|komputer)|hidupkan ulang)\b", low):
        kind = "restart" if "restart" in low or "hidupkan ulang" in low else "shutdown"
        label = "Restart this PC" if kind == "restart" else "Shut down this PC"
        entry = create_approval(kind, f"The user asked to {kind} this PC.", f"{kind} /s or /r (5s delay)", label, timeout_s=300)
        return (f"Approval #{entry['id']} created ('{label}', expires in 5 minutes). "
                f"Approve it in the HUD panel APPROVAL or say 'approve {entry['id']}', then 'shutdown FINAL'." )

    return None


# --------------------------------------------------------------------------
# Statistik sistem & cuaca
# --------------------------------------------------------------------------

def system_stats():
    out = {"cpu": 0.0, "mem": 0.0, "disk": 0.0}
    try:
        import ctypes
        class _MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        ms = _MS(); ms.dwLength = ctypes.sizeof(_MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)) and ms.ullTotalPhys:
            out["mem"] = round(100.0 * (1 - ms.ullAvailPhys / ms.ullTotalPhys), 1)
        class _FT(ctypes.Structure):
            _fields_ = [("lo", ctypes.c_ulong), ("hi", ctypes.c_ulong)]
            def val(self):
                return (self.hi << 32) | self.lo
        idle, kern, user = _FT(), _FT(), _FT()
        if ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
            cur = (idle.val(), kern.val() + user.val())
            prev = getattr(system_stats, "_prev", None)
            system_stats._prev = cur
            if prev:
                d_idle = cur[0] - prev[0]; d_tot = (cur[0] + cur[1]) - (prev[0] + prev[1])
                if d_tot > 0:
                    out["cpu"] = round(max(0.0, min(100.0, 100.0 * (1 - d_idle / d_tot))), 1)
    except Exception as e:
        print(f"[jarvis] system_stats: {e}", file=sys.stderr)
    try:
        du = shutil.disk_usage(str(ROOT.anchor))
        if du.total:
            out["disk"] = round(100.0 * (1 - du.free / du.total), 1)
    except Exception:
        pass
    return out


def system_extra():
    uptime = 0; procs = 0
    try:
        import ctypes
        uptime = int(ctypes.windll.kernel32.GetTickCount64() / 1000)
    except Exception:
        pass
    try:
        out = _run(["powershell.exe", "-NoProfile", "-Command", "(Get-Process | Measure-Object).Count"], timeout=20)
        procs = int((out.stdout or "0").strip() or 0)
    except Exception:
        pass
    return {"uptime_s": uptime, "processes": procs}


def fmt_uptime(sec):
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def weather_now():
    try:
        url = ("https://api.open-meteo.com/v1/forecast?latitude=-6.2088&longitude=106.8456"
               "&current=temperature_2m,weather_code,wind_speed_10m&timezone=Asia%2FJakarta")
        req = _urlopen_mod.Request(url, headers={"User-Agent": "jarvis-overkill/1.0"})
        with _urlopen_mod.urlopen(req, timeout=10) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        c = d.get("current") or {}
        return {"ok": True, "temp": c.get("temperature_2m"),
                "code": c.get("weather_code"), "wind": c.get("wind_speed_10m"), "place": "Local"}
    except Exception as e:
        print(f"[jarvis] weather: {e}", file=sys.stderr)
        return {"ok": False}


# --------------------------------------------------------------------------
# Background tasks & routines (port dari Mark LVII)
# --------------------------------------------------------------------------

TASKS = {}
TASKS_LOCK = threading.Lock()


def _task_path(tid):
    return TASKS_DIR / f"{tid}.json"


def _save_task(t):
    try:
        _task_path(t["id"]).write_text(json.dumps(t, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def list_tasks():
    items = []
    for p in sorted(TASKS_DIR.glob("*.json")):
        try:
            items.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            continue
    with TASKS_LOCK:
        for t in TASKS.values():
            if all(x["id"] != t["id"] for x in items):
                items.append(t)
    return sorted(items, key=lambda x: x.get("created", 0), reverse=True)


def run_task(tid, text):
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if not t:
            return
        t["status"] = "running"; t["started"] = datetime.now().isoformat(timespec="seconds")
        _save_task(t)
    prompt = (f"{SYSTEM_PROMPT}\n\nTUGAS BACKGROUND (kerjakan sampai selesai, lalu laporkan hasil akhir dengan bukti):\n{text}")
    reply, failed = run_opencode(prompt)
    with TASKS_LOCK:
        t["status"] = "failed" if failed else "done"
        t["result"] = redact_secrets(reply)[:4000]
        t["finished"] = datetime.now().isoformat(timespec="seconds")
        _save_task(t)


def create_task(text):
    tid = datetime.now().strftime("task-%Y%m%d-%H%M%S")
    t = {"id": tid, "text": text, "status": "queued",
         "created": time.time(), "result": "", "started": "", "finished": ""}
    with TASKS_LOCK:
        TASKS[tid] = t
        _save_task(t)
    threading.Thread(target=run_task, args=(tid, text), daemon=True).start()
    return t


def cancel_task(tid):
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if t and t["status"] in ("queued", "running"):
            t["status"] = "cancelled"
            t["finished"] = datetime.now().isoformat(timespec="seconds")
            _save_task(t)
            return True
    # juga dari disk (task dari run sebelumnya)
    p = _task_path(tid)
    if p.is_file():
        try:
            t = json.loads(p.read_text(encoding="utf-8"))
            if t.get("status") in ("queued", "running"):
                t["status"] = "cancelled"; t["finished"] = datetime.now().isoformat(timespec="seconds")
                p.write_text(json.dumps(t, ensure_ascii=False, indent=2), encoding="utf-8")
                return True
        except Exception:
            pass
    return False


def load_routines():
    try:
        return json.loads(ROUTINES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_routines(routines):
    try:
        ROUTINES_FILE.write_text(json.dumps(routines, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _parse_hhmm(s):
    try:
        h, m = [int(x) for x in str(s).split(":")[:2]]
        return h, m
    except Exception:
        return None


def routines_loop():
    while True:
        try:
            _expire_approvals(_load_approvals())
            now = datetime.now()
            routines = load_routines()
            changed = False
            for r in routines:
                if not r.get("enabled", True):
                    continue
                every = r.get("every_minutes")
                if every:
                    last = r.get("_last_run_ts", 0)
                    if time.time() - last >= int(every) * 60:
                        r["_last_run_ts"] = time.time(); changed = True
                        create_task(r.get("text", ""))
                else:
                    at = _parse_hhmm(r.get("at", ""))
                    if at and (now.hour, now.minute) == at and now.strftime("%Y-%m-%d") != r.get("_last_run_day"):
                        r["_last_run_day"] = now.strftime("%Y-%m-%d"); changed = True
                        create_task(r.get("text", ""))
            if changed:
                save_routines(routines)
        except Exception as e:
            print(f"[jarvis] routines loop: {e}", file=sys.stderr)
        time.sleep(20)


def try_task_command(text):
    low = text.strip().lower()
    mm = re.match(r"^(?:tugas|kerjakan di background|background task|jalankan di belakang)[:\s]+(.+)$", text.strip(), re.I | re.S)
    if mm:
        body_text = mm.group(1).strip()
        if body_text:
            t = create_task(body_text)
            return f"Task {t['id']} created and running in the background. Check it later ('list tasks')."
    if re.search(r"\b(daftar|list|lihat|show)\b.{0,20}\b(tugas|tasks?)\b", low) or low in ("tugas", "tasks"):
        items = list_tasks()
        if not items:
            return "No background tasks yet."
        out = []
        for t in items[:10]:
            res = (" — " + (t.get("result") or "")[:140].replace("\n", " ")) if t.get("result") else ""
            out.append(f"{t['id']} [{t.get('status')}] {t.get('text','')[:80]}{res}")
        return "Tasks:\n" + "\n".join(out)
    cm = re.search(r"\b(batalkan|stop|cancel).{0,20}\b(task|tugas)\s*(task-[\w-]+)?", low)
    if cm and ("task-" in low):
        tid = re.search(r"task-[\w-]+", low).group(0)
        return f"Task {tid} cancelled." if cancel_task(tid) else f"Task {tid} not found / already finished."
    return None


# --------------------------------------------------------------------------
# Approval Center (audit + antrean): timeout = deny, selalu tercatat
# --------------------------------------------------------------------------

def _audit(action, detail=""):
    try:
        with open(AUDIT_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                                "action": action, "detail": str(detail)[:500]}, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _load_approvals():
    try:
        items = json.loads(APPROVALS_FILE.read_text(encoding="utf-8"))
        return items if isinstance(items, list) else []
    except Exception:
        return []


def _save_approvals(items):
    try:
        APPROVALS_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _expire_approvals(items):
    now = time.time()
    changed = False
    for it in items:
        if it.get("status") == "pending" and it.get("expires_at", 0) <= now:
            it["status"] = "expired"; it["decided_at"] = now
            _audit("approval.expired", it.get("id", ""))
            changed = True
    return items, changed


def create_approval(kind, reason, command, context_label="", timeout_s=300):
    items, _ = _expire_approvals(_load_approvals())
    aid = f"apr-{int(time.time()*1000)}"
    entry = {"id": aid, "kind": kind, "reason": reason, "command": command,
             "context_label": context_label, "status": "pending",
             "created": time.time(), "expires_at": time.time() + timeout_s,
             "timeout_s": timeout_s, "scope": ""}
    items.append(entry)
    _save_approvals(items[-200:])
    _audit("approval.created", f"{aid} {kind} {command[:120]}")
    return entry


def decide_approval(aid, decision, scope=""):
    items, _ = _expire_approvals(_load_approvals())
    for it in items:
        if it.get("id") == aid:
            if it.get("status") != "pending":
                return {"ok": False, "message": f"Approval {aid} already {it.get('status')}."}
            it["status"] = "approved" if decision == "approve" else "denied"
            it["scope"] = scope or "once"
            it["decided_at"] = time.time()
            _save_approvals(items)
            _audit(f"approval.{'approved' if decision=='approve' else 'denied'}", f"{aid} scope={it['scope']}")
            return {"ok": True, "id": aid, "status": it["status"]}
    return {"ok": False, "message": f"Approval {aid} not found."}


def list_approvals(pending_only=True):
    items, changed = _expire_approvals(_load_approvals())
    if changed:
        _save_approvals(items)
    if pending_only:
        items = [i for i in items if i.get("status") == "pending"]
    items.sort(key=lambda x: x.get("created", 0))
    return items


# --------------------------------------------------------------------------
# Connector Health (status asli, tanpa membaca nilai secret)
# --------------------------------------------------------------------------

def connector_health():
    now = time.time()
    if CONNECTORS_CACHE["data"] is not None and now - CONNECTORS_CACHE["ts"] < 20:
        return CONNECTORS_CACHE["data"]
    servers = {}
    try:
        cfg = json.loads((ROOT / "opencode.json").read_text(encoding="utf-8"))
        servers = (((cfg.get("mcp") or {}).get("servers")) or {})
    except Exception:
        servers = {}
    try:
        _read_user_env()
    except Exception:
        pass
    out = {}
    for name, spec in servers.items():
        disabled = bool(spec.get("disabled"))
        oauth = spec.get("oauth") or {}
        env_names = []
        for v in (oauth.get("client_id"), oauth.get("client_secret")):
            m = re.match(r"^\{env:([A-Za-z0-9_]+)\}$", str(v or ""))
            if m:
                env_names.append(m.group(1))
        for v in ((spec.get("environment") or {}).values()):
            m = re.match(r"^\{env:([A-Za-z0-9_]+)\}$", str(v or ""))
            if m:
                env_names.append(m.group(1))
        has_env = all(bool(os.environ.get(n)) for n in env_names) if env_names else True
        if name in ("figma", "canva", "drawio", "robloxstudio"):
            status = "excluded"
        elif disabled:
            status = "disabled"
        elif not has_env:
            status = "needs-env"
        else:
            status = "enabled"
        out[name] = {"status": status, "env": env_names, "env_ok": has_env}
    # Fish TTS lewat REST langsung (bukan MCP) — status dari konfigurasi voice
    try:
        _read_user_env()
        out["fish-audio"] = {"status": "tts-ready" if (FISH_API_KEY and FISH_REF_ID) else "unconfigured",
                             "env": ["FISH_API_KEY", "FISH_REF_ID"],
                             "env_ok": bool(FISH_API_KEY and FISH_REF_ID)}
    except Exception:
        pass
    CONNECTORS_CACHE.update(ts=now, data=out)
    return out


# --------------------------------------------------------------------------
# Window Scenes (preset tata letak; tiap aksi terverifikasi per item)
# --------------------------------------------------------------------------

def load_scenes():
    try:
        d = json.loads(SCENES_FILE.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("scenes"), list):
            return d["scenes"]
    except Exception:
        pass
    return [
        {"name": "focus", "label": "Focus mode",
         "actions": [{"app": "*", "action": "minimize", "except": True}]},
        {"name": "render", "label": "Render mode",
         "actions": [{"app": "chrome", "action": "snapLeft"},
                     {"app": "blender", "action": "snapRight"}]},
        {"name": "content", "label": "Content mode",
         "actions": [{"app": "chrome", "action": "maximize"}]},
    ]


def run_scene(name):
    scenes = load_scenes()
    scene = next((s for s in scenes if str(s.get("name", "")).lower() == str(name).lower()), None)
    if not scene:
        return {"reply": f"Scene '{name}' not found. Scenes: " + ", ".join(s['name'] for s in scenes), "type": "toast"}
    report = []
    for a in scene.get("actions") or []:
        act = str(a.get("action") or "").lower()
        app = str(a.get("app") or "")
        if act not in ("minimize", "maximize", "restore", "snapleft", "snapright", "focus"):
            report.append(f"{app or 'all'}: skipped (unknown action '{act}')")
            continue
        ctl = "snapLeft" if act == "snapleft" else "snapRight" if act == "snapright" else act
        if app == "*" and a.get("except"):
            r = run_window_ctl("list")
            wins = (r or {}).get("windows") or []
            for w in wins:
                proc = w.get("process") or ""
                if proc.lower() in ("chrome", "auron") or "auron" in (w.get("title") or "").lower():
                    continue
                rr = run_window_ctl(ctl, proc)
                report.append(f"{proc}: {'OK' if (rr or {}).get('ok') else 'FAILED'}")
        elif app:
            rr = run_window_ctl(ctl, app)
            ok = bool((rr or {}).get("ok"))
            err = (rr or {}).get("message") or ""
            report.append(f"{app}: {'OK' if ok else 'FAILED' + (' — ' + err if err else '')}")
        else:
            rr = run_window_ctl(ctl, "")
            report.append(f"front window: {'OK' if (rr or {}).get('ok') else 'FAILED'}")
    _audit("scene.run", name)
    return {"reply": f"Scene '{scene.get('label') or name}' done:\n" + "\n".join("- " + r for r in report),
            "type": "text", "title": f"SCENE · {str(name).upper()}"}


def try_scene_command(text):
    low = text.strip().lower()
    m = re.search(r"\b(?:scene|mode)\s+([a-z0-9\-_]+)\b", low)
    if not m and not re.search(r"\b(run|jalankan|aktifkan|pakai|use)\b.{0,20}\b(scene|mode)\b", low):
        return None
    name = m.group(1) if m else ""
    if name in ("render", "focus", "content", "fokus", "konten"):
        name = {"fokus": "focus", "konten": "content"}.get(name, name)
        out = run_scene(name)
        return out
    if name:
        scenes = load_scenes()
        if any(str(s.get("name", "")).lower() == name for s in scenes):
            return run_scene(name)
    return None


# --------------------------------------------------------------------------
# Brain: deterministik dulu, agent terakhir
# --------------------------------------------------------------------------

PLUGINS_DIR = ROOT / "plugins"
PLUGINS = []


def _load_plugins():
    PLUGINS.clear()
    if not PLUGINS_DIR.is_dir():
        return
    import importlib.util
    for p in sorted(PLUGINS_DIR.glob("*.py")):
        if p.name.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"jarvis_plugin_{p.stem}", p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, "handle"):
                PLUGINS.append((p.stem, mod))
        except Exception as e:
            print(f"[jarvis] plugin {p.name} gagal load: {e}", file=sys.stderr)


class _JarvisAPI:
    """API aman untuk plugin: util yang sudah terverifikasi, tanpa akses mentah."""

    @staticmethod
    def run_ps(script, timeout=30):
        return _run(_ps(script), timeout=timeout)

    @staticmethod
    def launch(path):
        _launch_resolved(Path(path))

    @staticmethod
    def redact(text):
        return redact_secrets(text)

    @staticmethod
    def log_undo(entry):
        log_undo(entry)

    @staticmethod
    def ask_agent(prompt, timeout=TIMEOUT):
        """Plugin memanggil brain agent untuk data terstruktur (mis. MCP Gmail/Calendar).
        Mengembalikan teks final agent (sudah diekstrak dari JSON events)."""
        reply, failed = run_opencode(f"{SYSTEM_PROMPT}\n\n{prompt}")
        if failed:
            raise RuntimeError(reply)
        return reply


def _tasks_items():
    """Items tasks untuk envelope stage (teks hasil sudah diredaksi)."""
    out = []
    for t in list_tasks()[:30]:
        out.append({
            "id": t.get("id", ""), "text": t.get("text", ""),
            "status": t.get("status", ""), "result": t.get("result", ""),
            "created": t.get("created", 0),
        })
    return out


class _LearnAPI:
    """Jembatan plugin learn -> server (run_ps/launch/ask_agent)."""

    @staticmethod
    def run_ps(script, timeout=30):
        return _run(_ps(script), timeout=timeout)

    @staticmethod
    def launch(path):
        _launch_resolved(Path(path))

    @staticmethod
    def redact(text):
        return redact_secrets(text)

    @staticmethod
    def log_undo(entry):
        log_undo(entry)

    @staticmethod
    def ask_agent(prompt, timeout=TIMEOUT):
        reply, failed = run_opencode(f"{SYSTEM_PROMPT}\n\n{prompt}")
        if failed:
            raise RuntimeError(reply)
        return reply


def try_plugins(text):
    """Plugin boleh balas string (→ toast) atau dict terstruktur
    {reply, type, title, items, url} — field teksnya diredaksi di sini."""
    if not PLUGINS:
        return None
    api = _JarvisAPI()
    for name, mod in PLUGINS:
        try:
            r = mod.handle(text, api)
        except Exception as e:
            print(f"[jarvis] plugin {name} error: {e}", file=sys.stderr)
            continue
        if isinstance(r, dict) and isinstance(r.get("reply"), str) and r["reply"].strip():
            items = []
            for it in (r.get("items") or []):
                if isinstance(it, dict):
                    items.append({k: (redact_secrets(v) if isinstance(v, str) else v) for k, v in it.items()})
                elif isinstance(it, str):
                    items.append(redact_secrets(it))
            return envelope(redact_secrets(r["reply"]),
                            str(r.get("type") or "text"),
                            redact_secrets(str(r.get("title") or "")),
                            items, str(r.get("url") or ""))
        if isinstance(r, str) and r.strip():
            return envelope(redact_secrets(r), "toast")
    return None


def _speak_text(text):
    """Versi bersih untuk TTS: buang markdown; teks panjang diringkas ke
    kalimat pertama yang bermakna agar TTS tidak membaca segalanya (Fase 3 Neon)."""
    t = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    t = re.sub(r"[*_#`>]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= 300:
        return t
    sents = re.split(r"(?<=[.!?])\s+", t)
    out = ""
    for s in sents:
        if not s.strip():
            continue
        if len(out) + len(s) + 1 > 280 and out:
            break
        out = (out + " " + s.strip()).strip()
        if len(out) >= 180:
            break
    return (out or t)[:300]


def envelope(reply, type_="text", title="", items=None, url=""):
    """Kontrak /ask terstruktur: reply selalu ada (fallback klien lama),
    type mengarahkan HUD stage, items untuk stage kaya, speak untuk TTS."""
    return {
        "reply": reply,
        "speak": _speak_text(reply),
        "type": type_,
        "title": title or "",
        "items": items or [],
        "url": url or "",
    }


def _is_clipboard_read(text):
    low = (text or "").lower()
    return "clipboard" in low and ("isi" in low or "apa" in low)


def ask_brain(text):
    """Return envelope dict (kontrak baru). Handler /ask meneruskannya apa adanya."""
    low = text.strip().lower()
    # Watch & Learn: catat perintah teks selama sesi belajar aktif
    try:
        import learn_mode as _lm
        _lm.record_text(text, source="ask")
        _learn = _lm.handle_learn_command(text, _LearnAPI())
        if _learn is not None:
            if isinstance(_learn, dict):
                return _learn
            return envelope(redact_secrets(str(_learn)), "toast")
    except Exception as e:
        print(f"[jarvis] learn mode error: {e}", file=sys.stderr)
    if re.search(r"\b(daftar|list|lihat|show)\b.{0,20}\b(tugas|tasks?)\b", low) or low.strip() in ("daftar tugas", "list tugas", "list tasks"):
        items = _tasks_items()
        return envelope("No background tasks yet." if not items else f"{len(items)} background tasks.",
                        "tasks", "BACKGROUND TASKS", items)
    scene = try_scene_command(text)
    if scene is not None:
        return scene
    win = try_window_command(text)
    if win is not None:
        if win.startswith("Window terbuka:") or win.startswith("Open windows:"):
            r = run_window_ctl("list")
            items = (r or {}).get("windows") or []
            return envelope(redact_secrets(win), "windows", "OPEN WINDOWS", items)
        return envelope(redact_secrets(win), "toast")
    inst = try_instant_action(text)
    if inst is not None:
        if inst.startswith("Screenshot saved:"):
            ts = int(time.time())
            return envelope(redact_secrets(inst), "screenshot", "SCREENSHOT",
                            url=f"/screenshot/latest?t={ts}")
        if _is_clipboard_read(text):
            return envelope(redact_secrets(inst), "text")
        return envelope(redact_secrets(inst), "toast")
    local = try_local_open(text)
    if local is not None:
        return envelope(redact_secrets(local), "toast")
    task = try_task_command(text)
    if task is not None:
        return envelope(redact_secrets(task), "toast")
    plug = try_plugins(text)
    if plug is not None:
        # Plugin rows (email/calendar) memanggil agent sendiri — jangan lewat
        # jalur generic di bawah yang akan menimpa stage-nya dengan teks.
        return plug

    if pick_brain() == "echo":
        return envelope(f"[Echo mode — the opencode CLI isn't visible to the server] Your question: {text}\n"
                        "Make sure `opencode` is on PATH (or install @opencode/cli), then restart the server.", "text")

    prompt = f"{SYSTEM_PROMPT}\n\nPERINTAH USER (kerjakan sekarang):\n{text}"
    reply, failed = run_opencode(prompt)
    if failed:
        return envelope(redact_secrets(reply), "text")
    if is_intent_only(reply):
        corrective = (prompt + "\n\nPREVIOUS ATTEMPT FAILED: you only said you would run it without calling any tool. "
                      "In THIS run you MUST call the right tool(s) to completion and verify (read the result), then report.")
        reply2, failed2 = run_opencode(corrective)
        if not failed2 and not is_intent_only(reply2):
            return envelope(redact_secrets(reply2), "text")
        if not failed2:
            return envelope(redact_secrets(reply2 + " (Note: that was still only intent — no verified action.)"), "text")
        return envelope(redact_secrets(reply + " (Re-execution attempt failed.)"), "text")
    return envelope(redact_secrets(reply), "text")


# --------------------------------------------------------------------------
# HTTP handler
# --------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            return json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            return {}

    def _tts_post(self, body=None):
        """POST /tts {text, ref_id?, model?, api_key?} -> audio/mpeg (Fish Audio).
        Tanpa key/ref valid -> 503 agar HUD otomatis jatuh ke suara browser.
        Body diteruskan dari do_POST (sudah dibaca sekali — jangan baca ulang)."""
        body = body or {}
        text = str(body.get("text") or "").strip()
        if not text:
            self._send(400, json.dumps({"error": "text kosong"}))
            return
        _read_user_env()
        key = FISH_API_KEY or str(body.get("api_key") or "").strip()
        ref = str(body.get("ref_id") or FISH_REF_ID or "").strip()
        model = str(body.get("model") or FISH_MODEL or "s2.1-pro-free").strip()
        if not key or not ref:
            self._send(503, json.dumps({"error": "fish not configured", "need": ["FISH_API_KEY", "FISH_REF_ID"]}))
            return
        payload = {"text": text[:1200], "reference_id": ref, "model": model, "format": "mp3"}
        try:
            data = json.dumps(payload).encode("utf-8")
            req = _urlopen_mod.Request(
                "https://api.fish.audio/v1/tts", data=data, method="POST",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            )
            with _urlopen_mod.urlopen(req, timeout=60) as r:
                audio = r.read()
            if not audio:
                raise ValueError("empty audio")
        except Exception as e:
            print(f"[jarvis] fish tts gagal: {e}", file=sys.stderr)
            self._send(502, json.dumps({"error": f"fish gagal: {e}"}))
            return
        self._send(200, audio, "audio/mpeg")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/voice_status":
            _read_user_env()
            self._send(200, json.dumps({
                "configured": bool(FISH_API_KEY and FISH_REF_ID),
                "model": FISH_MODEL, "ref_set": bool(FISH_REF_ID),
            }))
            return
        if path == "/health":
            self._send(200, json.dumps({"ok": True, "brain": pick_brain(), "model": MODEL}))
            return
        if path == "/stats":
            st = system_stats(); st.update(system_extra())
            st["uptime"] = fmt_uptime(st.get("uptime_s", 0))
            self._send(200, json.dumps(st))
            return
        if path == "/weather":
            self._send(200, json.dumps(weather_now()))
            return
        if path == "/windows":
            r = run_window_ctl("list")
            self._send(200, json.dumps(r or {"ok": False, "windows": []}))
            return
        if path == "/connectors":
            self._send(200, json.dumps({"connectors": connector_health()}))
            return
        if path == "/approvals":
            items = list_approvals(pending_only=True)
            pub = [{k: i.get(k) for k in ("id", "kind", "reason", "command", "context_label", "created", "expires_at", "timeout_s")} for i in items]
            self._send(200, json.dumps({"approvals": pub, "count": len(pub)}))
            return
        if path == "/scenes":
            self._send(200, json.dumps({"scenes": load_scenes()}))
            return
        if path == "/tasks":
            pub = [{k: t.get(k) for k in ("id", "text", "status", "created", "started", "finished", "result")} for t in list_tasks()[:30]]
            self._send(200, json.dumps({"tasks": pub}))
            return
        if path == "/routines":
            self._send(200, json.dumps({"routines": load_routines()}))
            return
        if path == "/plugins":
            self._send(200, json.dumps({"plugins": [n for n, _ in PLUGINS]}))
            return
        if path == "/learn/status":
            try:
                import learn_mode as _lm
                self._send(200, json.dumps(_lm.status()))
            except Exception as e:
                self._send(500, json.dumps({"error": str(e)}))
            return
        if path == "/learn/skills":
            try:
                import learn_mode as _lm
                self._send(200, json.dumps({"skills": _lm.list_skills()}))
            except Exception as e:
                self._send(500, json.dumps({"error": str(e)}))
            return
        if path == "/screenshot/latest":
            shots = sorted((ROOT / "screenshots").glob("shot-*.png"), key=lambda p: p.stat().st_mtime, reverse=True) \
                if (ROOT / "screenshots").is_dir() else []
            if not shots:
                self._send(404, json.dumps({"error": "belum ada screenshot"}))
                return
            self._send(200, shots[0].read_bytes(), "image/png")
            return
        if path == "/auron_data.js" and self.headers.get("X-Auron-Hero") == "1":
            hero_js = r'''
window.AURON_DATA = {
  owner: "there",
  greeting: "Welcome back. Here's your brief.",
  language: "en-US",
  modeLabel: "READY MODE · ENGLISH DEFAULT",
  connectors: [
    { name: "AURON Brain (OpenCode)", online: true },
    { name: "Gmail (official Google)", online: false },
    { name: "Calendar (official Google)", online: false },
    { name: "GitHub MCP (Tom)", online: false },
    { name: "Fish Audio", online: false },
    { name: "Notion MCP", online: false },
    { name: "Metricool MCP", online: false },
    { name: "RevenueCat MCP", online: false },
    { name: "Buffer MCP", online: false },
    { name: "Meta Ads MCP", online: false }
  ],
  stats: [
    { label: "Focus today", value: 0, display: "—" },
    { label: "Unanswered inbox", value: 0, display: "—" },
    { label: "Deadlines this week", value: 0, display: "—" }
  ],
  headline: [
    { label: "Mode", value: "Ready for any project" },
    { label: "Last brief", value: "Not run yet" },
    { label: "Active MCPs", value: "—" }
  ],
  chip: "Connect Gmail + Calendar, verify read-only, then work from the HUD",
  ticker: "AURON ready • Draft-only mode • Nothing is sent without permission • Edit auron_data.js • ",
  brief: ["Good morning.", "Example brief"],
  activity: ["auron_data.js loaded", "Waiting for a brief / voice command…"],
  priorities: ["Provide a first project"]
};
window.JARVIS_DATA = window.AURON_DATA;
'''
            self._send(200, hero_js, "text/javascript; charset=utf-8")
            return

        rel = "dashboard.html" if path in ("/", "") else path.lstrip("/").split("?")[0]
        target = (ROOT / rel).resolve()
        if ROOT not in target.parents and target != ROOT:
            self._send(403, json.dumps({"error": "forbidden"}))
            return
        if not target.is_file():
            self._send(404, json.dumps({"error": "not found"}))
            return
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".txt": "text/plain; charset=utf-8", ".mp3": "audio/mpeg",
                 ".md": "text/plain; charset=utf-8", ".png": "image/png",
                 ".json": "application/json; charset=utf-8"}.get(target.suffix, "application/octet-stream")
        self._send(200, target.read_bytes(), ctype)

    def do_POST(self):
        path = self.path.split("?")[0]
        body = self._json_body()
        if path == "/scenes/run":
            name = str(body.get("name", "")).strip()
            if not name:
                self._send(400, json.dumps({"error": "name kosong"}))
                return
            self._send(200, json.dumps(run_scene(name), ensure_ascii=False))
            return
        if path == "/approvals":
            kind = str(body.get("kind") or "generic").strip() or "generic"
            reason = str(body.get("reason") or "").strip()
            command = str(body.get("command") or "").strip()
            if not command:
                self._send(400, json.dumps({"error": "command kosong"}))
                return
            timeout_s = int(body.get("timeout_s") or 300)
            entry = create_approval(kind, reason, command, str(body.get("context_label") or ""), timeout_s)
            self._send(200, json.dumps({"approval": entry}, ensure_ascii=False))
            return
        m_apr = re.match(r"^/approvals/([^/]+)$", path)
        if m_apr:
            aid = m_apr.group(1)
            decision = str(body.get("decision") or "").strip().lower()
            scope = str(body.get("scope") or "once").strip().lower()
            if decision not in ("approve", "deny", "approved", "denied"):
                self._send(400, json.dumps({"error": "decision harus approve/deny"}))
                return
            decision = "approve" if decision.startswith("approve") else "deny"
            if scope not in ("once", "session", "always"):
                scope = "once"
            res = decide_approval(aid, decision, scope)
            code = 200 if res.get("ok") else 404
            self._send(code, json.dumps(res, ensure_ascii=False))
            return
        if path == "/tts":
            self._tts_post(body)
            return
        if path == "/voice_status":
            _read_user_env()
            self._send(200, json.dumps({
                "configured": bool(FISH_API_KEY and FISH_REF_ID),
                "model": FISH_MODEL, "ref_set": bool(FISH_REF_ID),
            }))
            return
        if path == "/ask":
            text = str(body.get("text", "")).strip()
            if not text:
                self._send(400, json.dumps({"error": "empty text"}))
                return
            env = ask_brain(text)
            if not isinstance(env, dict):
                env = envelope(str(env), "text")
            self._send(200, json.dumps(env, ensure_ascii=False))
            return
        if path == "/tasks":
            text = str(body.get("text", "")).strip()
            if not text:
                self._send(400, json.dumps({"error": "empty text"}))
                return
            t = create_task(text)
            self._send(200, json.dumps({"task": {k: t.get(k) for k in ("id", "text", "status", "created")}}, ensure_ascii=False))
            return
        if path == "/routines":
            name = str(body.get("name", "routine")).strip() or "routine"
            text = str(body.get("text", "")).strip()
            if not text:
                self._send(400, json.dumps({"error": "text kosong"}))
                return
            routines = load_routines()
            entry = {"name": name, "text": text, "enabled": bool(body.get("enabled", True))}
            if body.get("every_minutes"):
                entry["every_minutes"] = int(body["every_minutes"])
            elif body.get("at"):
                entry["at"] = str(body["at"])
            else:
                entry["every_minutes"] = 60
            routines = [r for r in routines if r.get("name") != name] + [entry]
            save_routines(routines)
            self._send(200, json.dumps({"routine": entry}, ensure_ascii=False))
            return
        self._send(404, json.dumps({"error": "not found"}))


if __name__ == "__main__":
    _load_plugins()
    threading.Thread(target=routines_loop, daemon=True).start()
    print(f"JARVIS OVERKILL jalan di http://localhost:{PORT}  (otak: {pick_brain()}, model: {MODEL or 'default'})", file=sys.stderr)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
