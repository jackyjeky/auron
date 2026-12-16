# Plugins

Drop one Python file into `plugins/`; it is auto-loaded when the server starts. Implement:

```python
def handle(text, jarvis):
    if text.strip().lower() == "hello plugin":
        return "Plugin hello active."
    return None
```

`jarvis` provides safe helpers: `run_ps()`, `launch()`, `redact()`, `log_undo()`, and `ask_agent()` for structured agent calls.

Return a string for a toast, or a dict envelope:

```python
{"reply": "...", "type": "email|calendar|windows|tasks|screenshot|text|toast",
 "title": "...", "items": [...], "url": "..."}
```

Keep plugins local and secret-free. Do not commit tokens, personal paths, or private project credentials. See `plugins/hello.py` for a complete example.
