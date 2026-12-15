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
    if re.search(r"\b(email|inbox|mail|surat)\b", low) and re.search(r"\b(terakhir|terbaru|semua|daftar|tampilkan|baca|list|show|latest|recent|most)\b", low):
        return "email"
    if re.search(r"\b(agenda|jadwal|kalender|calendar|acara hari ini|meeting hari ini|what'?s on|today'?s agenda|schedule today)\b", low):
        return "calendar"
    return None


def _agent_prompt(kind, n=8):
    if kind == "email":
        return (
            "Use the Gmail MCP tools (search/list threads) to read the "
            f"most recent {n} emails in the inbox. Reply with ONLY a JSON array (no other text, no code fence) "
            'with fields: [{"from":"...","subject":"...","time":"...","snippet":"..."}]. '
            "Snippet max 160 characters. Never send or change anything."
        )
    return (
        "Use the Google Calendar MCP tools (list events / today's events) to read TODAY's agenda "
        "(Asia/Jakarta timezone). You MUST call the tool first. "
        'If there are events: reply with ONLY a JSON array [{"when":"HH:MM-HH:MM","title":"<title>","now":false}] '
        "(now=true only for an event happening right now). "
        "If there are none: reply exactly [] (empty array). Change nothing. "
        "No extra text, no code fence."
    )


def handle(text, jarvis):
    kind = _want(text)
    if not kind:
        return None
    try:
        raw = jarvis.ask_agent(_agent_prompt(kind))
    except Exception as e:
        return {"reply": f"Couldn't read {'email' if kind=='email' else 'calendar'}: {e}", "type": "toast"}
    if not raw or not str(raw).strip():
        return {"reply": "No data could be read (MCP not signed in / empty).", "type": "toast"}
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
        return {"reply": s.strip()[:2000], "type": "text", "title": "LATEST INBOX" if kind == "email" else "AGENDA"}
    if candidates and not items:
        # Ada array ter-parse tapi kosong = memang tidak ada agenda/email
        if kind == "calendar":
            return {"reply": "No events today.", "type": "calendar",
                    "title": "TODAY'S AGENDA", "items": []}
        return {"reply": "No recent emails.", "type": "email",
                "title": "LATEST INBOX", "items": []}
    if kind == "email":
        clean = [{
            "from": str(it.get("from") or it.get("sender") or "(no sender)"),
            "subject": str(it.get("subject") or it.get("title") or "(no subject)"),
            "time": str(it.get("time") or it.get("date") or ""),
            "snippet": str(it.get("snippet") or it.get("body") or "")[:400],
            "url": str(it.get("url") or ""),
        } for it in items]
        return {"reply": f"{len(clean)} latest emails.", "type": "email",
                "title": "LATEST INBOX", "items": clean}
    clean = [{
        "when": str(it.get("when") or it.get("time") or ""),
        "title": str(it.get("title") or it.get("what") or ""),
        "now": bool(it.get("now")),
        "where": str(it.get("where") or it.get("location") or ""),
    } for it in items]
    return {"reply": f"{len(clean)} events today." if clean else "No events today.",
            "type": "calendar", "title": "TODAY'S AGENDA", "items": clean}
