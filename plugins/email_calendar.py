"""Plugin email + kalender JARVIS OVERKILL.

Sumber data: MCP resmi Google Workspace lewat OpenCode agent (bukan scraping
teks). Plugin ini membangun prompt terstruktur ke agent via `jarvis.ask_agent`
dan mengembalikan envelope stage {type: email|calendar, items} ke HUD,
sehingga kartu email bisa di-expand dan timeline kalender terbaca rapi.

Kontrak plugin: handle(text, jarvis) -> str | dict | None. Dict diteruskan
apa adanya (field teks diredaksi server). Tanpa MCP Gmail/Calendar yang
login, agent akan bilang terus terang — plugin tidak mengarang item.
"""
import re


def _want(text):
    low = text.strip().lower()
    if re.search(r"\b(email|inbox|surat)\b", low) and re.search(r"\b(terakhir|terbaru|semua|daftar|tampilkan|baca|list)\b", low):
        return "email"
    if re.search(r"\b(agenda|jadwal|kalender|calendar|acara hari ini|meeting hari ini)\b", low):
        return "calendar"
    return None


def _agent_prompt(kind, n=8):
    if kind == "email":
        return (
            "Gunakan tool Gmail MCP (search/list threads) untuk membaca "
            f"{n} email terakhir di inbox. Balas HANYA dengan JSON array (tanpa teks lain, tanpa code fence) "
            'dengan field: [{"from":"...","subject":"...","time":"...","snippet":"..."}]. '
            "Snippet maksimal 160 karakter. Jangan kirim/ubah apa pun."
        )
    return (
        "Gunakan tool Google Calendar MCP (list events / events hari ini) untuk membaca agenda HARI INI "
        "(timezone Asia/Jakarta). WAJIB panggil tool-nya dulu. "
        'Kalau ada acara: balas HANYA JSON array [{"when":"HH:MM-HH:MM","title":"<judul>","now":false}] '
        "(now=true hanya untuk acara yang sedang berlangsung sekarang). "
        "Kalau tidak ada acara: balas persis [] (array kosong). Jangan ubah apa pun. "
        "Tanpa teks tambahan, tanpa code fence."
    )


def handle(text, jarvis):
    kind = _want(text)
    if not kind:
        return None
    try:
        raw = jarvis.ask_agent(_agent_prompt(kind))
    except Exception as e:
        return {"reply": f"Gagal membaca {'email' if kind=='email' else 'kalender'}: {e}", "type": "toast"}
    if not raw or not str(raw).strip():
        return {"reply": "Tidak ada data yang terbaca (MCP belum login / kosong).", "type": "toast"}
    # Ekstrak array JSON dari balasan agent (tahan code fence / teks pengantar)
    import json as _json
    s = str(raw)
    candidates = []
    fenced = re.search(r"```(?:json)?\s*(\[[\s\S]*?\])\s*```", s)
    if fenced:
        candidates.append(fenced.group(1))
    m = re.search(r"\[[\s\S]*\]", s)
    if m and (not candidates or m.group(0) != candidates[0]):
        candidates.append(m.group(0))
    items = []
    for cand in candidates:
        try:
            parsed = _json.loads(cand)
            if isinstance(parsed, list):
                items = [it for it in parsed if isinstance(it, dict)][:12]
                break
        except Exception:
            continue
    if not candidates:
        # Tidak ada JSON array sama sekali -> teks jujur (tidak dikarang)
        return {"reply": s.strip()[:2000], "type": "text", "title": "INBOX TERAKHIR" if kind == "email" else "AGENDA"}
    if candidates and not items:
        # Ada array ter-parse tapi kosong = memang tidak ada agenda/email
        if kind == "calendar":
            return {"reply": "Tidak ada agenda hari ini.", "type": "calendar",
                    "title": "AGENDA HARI INI", "items": []}
        return {"reply": "Tidak ada email terakhir.", "type": "email",
                "title": "INBOX TERAKHIR", "items": []}
    if kind == "email":
        clean = [{
            "from": str(it.get("from") or it.get("sender") or "(tanpa pengirim)"),
            "subject": str(it.get("subject") or it.get("title") or "(tanpa subjek)"),
            "time": str(it.get("time") or it.get("date") or ""),
            "snippet": str(it.get("snippet") or it.get("body") or "")[:400],
            "url": str(it.get("url") or ""),
        } for it in items]
        return {"reply": f"{len(clean)} email terakhir.", "type": "email",
                "title": "INBOX TERAKHIR", "items": clean}
    clean = [{
        "when": str(it.get("when") or it.get("time") or ""),
        "title": str(it.get("title") or it.get("what") or ""),
        "now": bool(it.get("now")),
        "where": str(it.get("where") or it.get("location") or ""),
    } for it in items]
    return {"reply": f"{len(clean)} agenda hari ini." if clean else "Tidak ada agenda hari ini.",
            "type": "calendar", "title": "AGENDA HARI INI", "items": clean}
