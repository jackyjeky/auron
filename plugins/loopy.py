"""Plugin Loopiverse/TheLoopyHub untuk AURON.

Menjembatani proyek konten yang sudah ada di %USERPROFILE%\\claude-reels-kit
(YouTube tokens/scripts + pipeline loop konten) ke HUD Auron. TIDAK menyimpan
atau mengopi token apa pun — hanya memanggil script proyek yang sudah ada,
dan hasilnya (analytics/stats) dikembalikan sebagai envelope stage.

Perintah yang dikenali (EN/ID):
  - "loopy stats" / "youtube stats" / "statistik youtube" -> stats channel
  - "loopy pipeline" / "loop status" -> ringkasan pipeline konten
  - "loopy repo" -> info repo GitHub loopiverse (lewat agent GitHub MCP)
Posting/upload TIDAK dilakukan dari plugin ini (approval per konten tetap
di proyek aslinya, sesuai aturan Loopiverse: riset otomatis, posting approval).
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path.home() / "claude-reels-kit"
YT = ROOT / "youtube"
# Python env proyek (punya googleapiclient) — project scripts tidak jalan di python global
PROJECT_PY = ROOT / "tts-env" / "Scripts" / "python.exe"


def _run_py(script, args, timeout=120):
    py = str(PROJECT_PY) if PROJECT_PY.is_file() else "python"
    cmd = [py, str(script), *args] if script.suffix == ".py" else ["node", str(script), *args]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(ROOT))
    return (out.returncode, (out.stdout or "").strip(), (out.stderr or "").strip())


def handle(text, jarvis):
    low = text.strip().lower()
    if not (ROOT.is_dir()):
        if re.search(r"\b(loopy|loopiverse|youtube stats)\b", low):
            return {"reply": f"Project folder not found: {ROOT}", "type": "toast"}
        return None

    if re.search(r"\b(youtube|yt|loopy|loopiverse)\b.{0,30}\b(stats|statistik|analytics|views?|subs)", low) \
            or re.search(r"\b(stats|statistik)\b.{0,20}\b(youtube|yt|loopy)", low) \
            or low.strip() in ("loopy stats", "youtube stats", "statistik youtube"):
        script = YT / "yt_stats.py"
        if not script.is_file():
            return {"reply": "yt_stats.py not found in the project folder.", "type": "toast"}
        try:
            rc, out, err = _run_py(script, ["--json"], timeout=120)
        except Exception as e:
            return {"reply": f"YouTube stats failed to run: {e}", "type": "toast"}
        if rc != 0 or not out:
            return {"reply": f"YouTube stats failed (rc={rc}): {(err or out)[:300]}", "type": "toast"}
        # Ambil JSON pertama dari output script
        m = re.search(r"\{[\s\S]*\}", out)
        if m:
            try:
                d = json.loads(m.group(0))
                items = []
                for k in ("subscriberCount", "viewCount", "videoCount"):
                    if k in d and d[k] is not None:
                        items.append({"title": str(k), "value": str(d[k])})
                if not items and isinstance(d, dict):
                    items = [{"title": str(k), "value": str(v)[:120]} for k, v in list(d.items())[:8]
                             if isinstance(v, (str, int, float))]
                if items:
                    return {"reply": "YouTube channel stats (TheLoopyHub).", "type": "tasks",
                            "title": "YOUTUBE STATS", "items": [
                                {"id": it["title"], "text": it["title"], "status": "done",
                                 "result": it["value"]} for it in items]}
            except Exception:
                pass
        return {"reply": out[:1800], "type": "text", "title": "YOUTUBE STATS"}

    if re.search(r"\b(loopy|loopiverse|pipeline|loop)\b.{0,30}\b(status|pipeline|radar|loop)\b", low) \
            or low.strip() in ("loopy pipeline", "loop status", "pipeline loopy"):
        pipe_readme = ROOT / "pipeline" / "README.md"
        radar = ROOT / "content-radar" / "ecosystem-loopiverse.md"
        src = pipe_readme if pipe_readme.is_file() else radar
        if not src.is_file():
            return {"reply": "Pipeline docs not found in the project folder.", "type": "toast"}
        try:
            txt = src.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            return {"reply": f"Couldn't read the pipeline doc: {e}", "type": "toast"}
        # Ambil baris urutan loop + status checklist terbuka
        head = "\n".join(txt.splitlines()[:40])[:1600]
        return {"reply": head, "type": "text", "title": "LOOPY PIPELINE"}

    if re.search(r"\b(loopy|loopiverse)\b.{0,30}\b(repo|github)\b", low):
        try:
            raw = jarvis.ask_agent(
                "Use the GitHub MCP tool to get repository jackyjeky/loopiverse "
                "(description, default branch, latest commit message). Reply in ONE short sentence.")
            return {"reply": str(raw)[:600], "type": "text", "title": "GITHUB · loopiverse"}
        except Exception as e:
            return {"reply": f"GitHub lookup failed: {e}", "type": "toast"}

    return None
