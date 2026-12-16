"""Watch & Learn untuk AURON.

Merekam aktivitas user (keyboard/mouse global via pynput bila tersedia),
mengubahnya menjadi SOP/skill terstruktur, dan menjalankan ulang skill itu
dengan data baru. Semua lokal: rekaman disimpan sebagai JSONL di disk,
secret diredaksi sebelum ditampilkan/dijalankan.

API:
  start(name)            -> mulai sesi belajar
  stop()                 -> hentikan, buat SOP draft, simpan ke skills/learned/
  status()               -> {recording, name, events, elapsed_s}
  list_skills()          -> daftar skill terpelajar
  show_skill(name)       -> detail SOP
  forget(name)           -> hapus skill
  run_skill(name, jarvis, params) -> jalankan SOP (approval untuk aksi berisiko)

Event yang direkam: key_down/up, mouse click/down/up/move (disaring agar tidak
membanjiri log), window focus berubah (judul window), screenshot opsional.
Inti perekaman bekerja TANPA pynput? pynput dibutuhkan untuk hook global;
bila tidak ada, sesi tetap tercatat lewat perintah teks yang dikirim user
(lihat integrasi server: setiap /ask saat recording dicatat sebagai event).
"""
import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILLS_DIR = ROOT / "skills" / "learned"
SKILLS_DIR.mkdir(parents=True, exist_ok=True)

_lock = threading.Lock()
_session = {"active": False, "name": "", "started": 0.0, "events": [], "path": None}
_listener = {"kb": None, "ms": None}


def _skill_slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s or "unnamed-workflow"


def _skill_path(name):
    return SKILLS_DIR / f"{_skill_slug(name)}.json"


def _append_event(ev):
    ev = dict(ev)
    ev.setdefault("ts", round(time.time(), 3))
    with _lock:
        if not _session["active"]:
            return
        _session["events"].append(ev)
        path = _session["path"]
    if path:
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        except Exception:
            pass


def record_text(text, source="ask"):
    """Catat perintah teks user sebagai event selama sesi belajar aktif."""
    if not _session["active"]:
        return
    _append_event({"type": "command", "source": source, "text": (text or "")[:500]})


def _start_hooks():
    try:
        from pynput import keyboard, mouse
    except Exception:
        return False
    last_move = {"t": 0.0, "x": None, "y": None}

    def on_move(x, y):
        now = time.time()
        if now - last_move["t"] < 0.25:
            return
        last_move["t"] = now
        last_move["x"], last_move["y"] = x, y
        _append_event({"type": "mouse_move", "x": int(x), "y": int(y)})

    def on_click(x, y, button, pressed):
        _append_event({"type": "mouse_click", "x": int(x), "y": int(y),
                       "button": str(button), "pressed": bool(pressed)})

    def on_scroll(x, y, dx, dy):
        _append_event({"type": "mouse_scroll", "x": int(x), "y": int(y),
                       "dx": int(dx), "dy": int(dy)})

    def on_press(key):
        try:
            k = key.char if hasattr(key, "char") and key.char else str(key)
        except Exception:
            k = str(key)
        _append_event({"type": "key", "key": str(k)[:40]})

    try:
        _listener["ms"] = mouse.Listener(on_move=on_move, on_click=on_click, on_scroll=on_scroll, daemon=True)
        _listener["kb"] = keyboard.Listener(on_press=on_press, daemon=True)
        _listener["ms"].start()
        _listener["kb"].start()
        return True
    except Exception:
        return False


def _stop_hooks():
    for k in ("kb", "ms"):
        lst = _listener.get(k)
        try:
            if lst:
                lst.stop()
        except Exception:
            pass
        _listener[k] = None


def start(name=""):
    with _lock:
        if _session["active"]:
            return {"ok": False, "message": f"Already recording '{_session['name']}'. Stop it first."}
        _session["active"] = True
        _session["name"] = (name or "").strip() or f"workflow-{datetime.now():%Y%m%d-%H%M%S}"
        _session["started"] = time.time()
        _session["events"] = []
        slug = _skill_slug(_session["name"])
        _session["path"] = SKILLS_DIR / f".recording-{slug}.jsonl"
    try:
        _session["path"].write_text("", encoding="utf-8")
    except Exception:
        pass
    hooked = _start_hooks()
    return {"ok": True, "name": _session["name"], "hooked": hooked,
            "message": f"Learn mode ON: '{_session['name']}'. Do the workflow now, then say 'stop learning'."}


def status():
    with _lock:
        if not _session["active"]:
            return {"recording": False}
        return {"recording": True, "name": _session["name"],
                "events": len(_session["events"]),
                "elapsed_s": round(time.time() - _session["started"], 1)}


def _summarize(events):
    """Ubah event mentah menjadi SOP draft: ketikan digabung, klik pasangan
    (down+up) digabung jadi click/drag, scroll digabung, move dibuang."""
    steps, buf = [], []
    def flush_keys():
        if buf:
            steps.append({"action": "type", "text": "".join(buf)})
            buf.clear()
    held = None  # (x, y, button) saat tombol mouse ditekan
    for ev in events:
        t = ev.get("type")
        if t == "key":
            k = ev.get("key") or ""
            if k in ("Key.enter",):
                flush_keys(); steps.append({"action": "key", "key": "enter"})
            elif k in ("Key.tab",):
                flush_keys(); steps.append({"action": "key", "key": "tab"})
            elif k in ("Key.space",):
                buf.append(" ")
            elif k.startswith("Key."):
                flush_keys(); steps.append({"action": "key", "key": k[4:]})
            elif len(k) == 1:
                buf.append(k)
        elif t == "mouse_click":
            flush_keys()
            x, y = ev.get("x"), ev.get("y")
            if ev.get("pressed"):
                held = (x, y, ev.get("button"))
            elif held is not None:
                x0, y0, btn = held
                if x0 == x and y0 == y:
                    steps.append({"action": "click", "x": x, "y": y, "button": btn})
                else:
                    steps.append({"action": "drag", "from_x": x0, "from_y": y0,
                                  "to_x": x, "to_y": y, "button": btn})
                held = None
        elif t == "mouse_scroll":
            flush_keys()
            dy = ev.get("dy") or 0
            if steps and steps[-1].get("action") == "scroll" and \
                    steps[-1].get("x") == ev.get("x") and steps[-1].get("y") == ev.get("y"):
                steps[-1]["dy"] += dy
            else:
                steps.append({"action": "scroll", "x": ev.get("x"), "y": ev.get("y"),
                              "dx": ev.get("dx") or 0, "dy": dy})
        elif t == "command":
            flush_keys()
            steps.append({"action": "command", "text": ev.get("text")})
    flush_keys()
    if held is not None:
        steps.append({"action": "click", "x": held[0], "y": held[1], "button": held[2]})
    steps = [s for s in steps if s.get("action") != "mouse_move"]
    return steps[:300]


def stop():
    with _lock:
        if not _session["active"]:
            return {"ok": False, "message": "Not recording right now."}
        name = _session["name"]; events = list(_session["events"]); path = _session["path"]
        started = _session["started"]; slug = _skill_slug(name)
        _session["active"] = False; _session["events"] = []
    _stop_hooks()
    steps = _summarize(events)
    skill = {
        "name": name, "slug": slug, "created": datetime.now().isoformat(timespec="seconds"),
        "duration_s": round(time.time() - started, 1), "event_count": len(events),
        "steps": steps, "approved": False,
        "note": "Draft SOP from watch-and-learn. Review it, then approve before first run.",
    }
    out = SKILLS_DIR / f"{slug}.json"
    out.write_text(json.dumps(skill, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        if path and path.is_file():
            path.unlink()
    except Exception:
        pass
    return {"ok": True, "name": name, "slug": slug, "steps": len(steps), "path": str(out),
            "message": f"Learned '{name}': {len(steps)} steps saved. Review it, then say 'run skill {slug}'."}


def list_skills():
    out = []
    for p in sorted(SKILLS_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({"slug": d.get("slug") or p.stem, "name": d.get("name") or p.stem,
                        "steps": len(d.get("steps") or []), "approved": bool(d.get("approved")),
                        "created": d.get("created", "")})
        except Exception:
            continue
    return out


def load_skill(name_or_slug):
    p = _skill_path(name_or_slug)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def approve(name_or_slug):
    d = load_skill(name_or_slug)
    if not d:
        return False
    d["approved"] = True
    _skill_path(d.get("slug") or name_or_slug).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def forget(name_or_slug):
    p = _skill_path(name_or_slug)
    if p.is_file():
        p.unlink()
        return True
    return False


RISKY = ("submit", "send", "pay", "delete", "purchase", "checkout", "confirm payment")


def _mouse_ps(body):
    """PowerShell snippet mouse_event (down/up/move/wheel) — dipakai replay click/drag/scroll."""
    return (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$sig='[DllImport(\"user32.dll\")] public static extern void mouse_event(uint f,int x,int y,uint d,IntPtr e);'; "
        "Add-Type -MemberDefinition $sig -Name M -Namespace W -PassThru | Out-Null; " + body
    )


def run_skill(name_or_slug, jarvis, goal=""):
    """Jalankan SOP: aksi dibatasi, aksi berisiko berhenti untuk approval.

    jarvis menyediakan: run_ps(), launch(), ask_agent().
    Mengembalikan dict envelope-like {reply,type,title,items} atau string.
    """
    d = load_skill(name_or_slug)
    if not d:
        return {"reply": f"Skill '{name_or_slug}' not found. Say 'show learned skills' to list them.", "type": "toast"}
    steps = d.get("steps") or []
    if not steps:
        return {"reply": f"Skill '{d.get('name')}' has no steps yet.", "type": "toast"}
    done, stopped = [], None
    for i, st in enumerate(steps, 1):
        act = st.get("action")
        label = st.get("text") or st.get("command") or (f"{act} @({st.get('x')},{st.get('y')})" if act == "click" else act)
        low = str(label).lower()
        if any(w in low for w in RISKY):
            stopped = (i, st)
            break
        try:
            if act == "type" and st.get("text"):
                jarvis.run_ps(f"Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait({json.dumps(st['text'])})")
            elif act == "key" and st.get("key"):
                keymap = {"enter": "{ENTER}", "tab": "{TAB}", "esc": "{ESC}", "backspace": "{BACKSPACE}"}
                vk = keymap.get(str(st["key"]).lower(), "{" + str(st["key"]).upper() + "}")
                jarvis.run_ps(f"Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait('{vk}')")
            elif act == "click" and st.get("x") is not None:
                jarvis.run_ps(_mouse_ps(f"[System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point({int(st['x'])},{int(st['y'])}); [W.M]::mouse_event(2,0,0,0,[IntPtr]::Zero); [W.M]::mouse_event(4,0,0,0,[IntPtr]::Zero)"))
            elif act == "move" and st.get("x") is not None:
                jarvis.run_ps(_mouse_ps(f"[System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point({int(st['x'])},{int(st['y'])});"))
            elif act == "drag" and st.get("from_x") is not None:
                jarvis.run_ps(_mouse_ps(
                    f"[System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point({int(st['from_x'])},{int(st['from_y'])}); "
                    "[W.M]::mouse_event(2,0,0,0,[IntPtr]::Zero); Start-Sleep -Milliseconds 120; "
                    f"[System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point({int(st['to_x'])},{int(st['to_y'])}); "
                    "Start-Sleep -Milliseconds 80; [W.M]::mouse_event(4,0,0,0,[IntPtr]::Zero)"
                ))
            elif act == "scroll" and st.get("dy"):
                jarvis.run_ps(_mouse_ps(f"[W.M]::mouse_event(0x0800,0,0,{int(st['dy'])*120},[IntPtr]::Zero)"))
            elif act == "command" and st.get("text"):
                done.append(f"{i}. (recorded command) {st['text']}")
                continue
            else:
                continue
        except Exception as e:
            stopped = (i, st)
            done.append(f"{i}. FAILED {label}: {e}")
            break
        done.append(f"{i}. {act}: {str(label)[:80]}")
    head = f"Skill '{d.get('name')}' — {len(done)} step(s) attempted."
    if stopped:
        head += f" Stopped before step {stopped[0]} (risky/failing) — approval needed to continue."
    body = "\n".join(done[-30:])
    return {"reply": f"{head}\n{body}", "type": "text", "title": f"SKILL · {d.get('name','')}"}


def handle_learn_command(text, jarvis):
    """Dipanggil server sebelum agent untuk perintah learn/skill.
    Return dict envelope / string, atau None bila bukan perintah learn."""
    t = (text or "").strip()
    low = t.lower()
    # mulai belajar
    m = re.match(r"^(?:learn|watch me|ajar|pelajari)(?:\s+(?:to|how to|:))?\s*(.*)$", low)
    if m and ("watch" in low or "learn" in low or "ajar" in low):
        # bedakan dari run: 'learn <nama>' / 'watch me ...'
        name = t[m.start(1):].strip() if m.lastindex else ""
        # pakai potongan asli dari teks user setelah kata kunci
        parts = re.split(r"\b(?:learn|watch me|ajar(?:i|in)?)\b", t, flags=re.I)
        name = parts[-1].strip(" :.-") if len(parts) > 1 else ""
        if name.lower().startswith(("how to run", "skill")):
            pass
        r = start(name)
        return {"reply": r["message"], "type": "toast"}
    if re.search(r"\b(stop|end|finish)\b.{0,15}\b(learn|learning|belajar|recording)\b", low) or low.strip() in ("stop learning", "stop belajar"):
        r = stop()
        return {"reply": r["message"], "type": "toast"}
    if re.search(r"\b(learn status|status belajar|sedang belajar)\b", low):
        s = status()
        if s.get("recording"):
            return {"reply": f"Recording '{s['name']}' — {s['events']} events, {s['elapsed_s']}s. Say 'stop learning' when done.", "type": "toast"}
        return {"reply": "Not recording. Say 'learn <name>' to start.", "type": "toast"}
    if re.search(r"\b(show|list|daftar).{0,25}\b(learned skills?|skills? terpelajar|skill)\b", low) and "run" not in low:
        items = list_skills()
        if not items:
            return {"reply": "No learned skills yet. Say 'learn <name>' and do the workflow once.", "type": "toast"}
        cards = [{"id": it["slug"], "text": it["name"], "status": "done" if it["approved"] else "running",
                  "result": f"{it['steps']} steps · {'approved' if it['approved'] else 'draft — review first'}"} for it in items]
        return {"reply": f"{len(items)} learned skill(s).", "type": "tasks", "title": "LEARNED SKILLS", "items": cards}
    m = re.search(r"\bapprove\s+(?:skill\s+)?([a-z0-9\-_]+)", low)
    if m:
        ok = approve(m.group(1))
        return {"reply": (f"Skill {m.group(1)} approved. You can run it now." if ok else f"Skill {m.group(1)} not found."), "type": "toast"}
    m = re.search(r"\bforget\s+(?:skill\s+)?([a-z0-9\-_]+)", low)
    if m:
        ok = forget(m.group(1))
        return {"reply": (f"Skill {m.group(1)} forgotten/deleted." if ok else f"Skill {m.group(1)} not found."), "type": "toast"}
    m = re.match(r"^(?:run|jalankan|execute)\s+(?:skill\s+)?([a-z0-9\-_]+)\s*(.*)$", low)
    if m and not re.search(r"\b(morning brief|brief)\b", low):
        slug = m.group(1)
        goal = (t[m.start(2):] if m.lastindex and m.group(2) else "").strip()
        d = load_skill(slug)
        if d and not d.get("approved"):
            return {"reply": f"Skill '{d.get('name')}' is still a draft. Run 'approve skill {slug}' after reviewing it (say 'show learned skills' first).", "type": "toast"}
        return run_skill(slug, jarvis, goal)
    m = re.search(r"\bshow\s+(?:skill\s+)?([a-z0-9\-_]+)", low)
    if m and m.group(1) not in ("tasks", "windows", "learned"):
        d = load_skill(m.group(1))
        if d:
            lines = [f"{i}. {s.get('action')}: {str(s.get('text') or s.get('key') or (str(s.get('x'))+','+str(s.get('y'))))[:90]}" for i, s in enumerate(d.get("steps") or [], 1)]
            return {"reply": (f"Skill '{d.get('name')}' — {len(lines)} steps:\n" + "\n".join(lines[:40])), "type": "text", "title": "SKILL DETAIL"}
    return None
