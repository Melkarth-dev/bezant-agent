import html
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import orchestrator, tracing

app = FastAPI(title="ShopAgent backend", version="0.1.0")

tracing.init()


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


@app.get("/health")
def health():
    return {"status": "ok", "mode": "fallback" if orchestrator.use_fallback() else "adk"}


@app.post("/chat")
async def chat(req: ChatRequest):
    session_id = req.session_id or uuid.uuid4().hex
    return await orchestrator.chat(session_id, req.message)


@app.get("/sessions")
def sessions():
    return {"sessions": tracing.list_sessions()}


@app.get("/sessions/{session_id}/trace")
def session_trace(session_id: str):
    calls = tracing.list_session(session_id)
    if not calls:
        raise HTTPException(status_code=404, detail="no trace for this session")
    return {"session_id": session_id, "tool_calls": calls}


@app.get("/trace/{session_id}", response_class=HTMLResponse)
def trace_page(session_id: str):
    calls = tracing.list_session(session_id)
    if not calls:
        raise HTTPException(status_code=404, detail="no trace for this session")
    rows = []
    for c in calls:
        error = f' <span style="color:#c92a2a">(error: {html.escape(c["error"])})</span>' if c["error"] else ""
        rows.append(
            "<div style='border:1px solid #dee2e6;border-radius:8px;padding:12px;margin:10px 0'>"
            f"<b>{html.escape(c['tool_name'])}</b> — {c['latency_ms']} ms — {html.escape(c['ts'])}{error}"
            f"<details><summary>args</summary><pre>{html.escape(str(c['args']))}</pre></details>"
            f"<details><summary>response</summary><pre>{html.escape(c['response'][:4000])}</pre></details>"
            "</div>"
        )
    return HTMLResponse(
        "<html><head><title>Why this recommendation — "
        + html.escape(session_id[:8])
        + "</title></head><body style='font-family:sans-serif;max-width:900px;margin:24px auto'>"
        + f"<h1>Why this recommendation? <small>{html.escape(session_id)}</small></h1>"
        + "<p>Full tool-call trace for this session (input, output, latency).</p>"
        + "".join(rows)
        + "</body></html>"
    )
