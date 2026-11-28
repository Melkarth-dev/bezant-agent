import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "tool_calls.db"
DB_PATH = os.environ.get("TRACE_DB_PATH", str(DEFAULT_DB))

SCHEMA = """
CREATE TABLE IF NOT EXISTS tool_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    args_json TEXT NOT NULL DEFAULT '{}',
    response_json TEXT NOT NULL DEFAULT '',
    latency_ms REAL NOT NULL DEFAULT 0,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_tool_calls_session ON tool_calls(session_id);
"""

MAX_RESPONSE_CHARS = 4000


def _conn() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    conn = _conn()
    with conn:
        conn.executescript(SCHEMA)
    conn.close()


def record(
    session_id: str,
    tool_name: str,
    args: dict,
    response,
    latency_ms: float,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    error: str | None = None,
) -> None:
    init()
    try:
        response_text = json.dumps(response, default=str)[:MAX_RESPONSE_CHARS]
    except Exception:
        response_text = str(response)[:MAX_RESPONSE_CHARS]
    conn = _conn()
    with conn:
        conn.execute(
            "INSERT INTO tool_calls (session_id, ts, tool_name, args_json, response_json, latency_ms, prompt_tokens, completion_tokens, error)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (
                session_id,
                datetime.now(timezone.utc).isoformat(),
                tool_name,
                json.dumps(args, default=str)[:MAX_RESPONSE_CHARS],
                response_text,
                round(float(latency_ms), 1),
                int(prompt_tokens or 0),
                int(completion_tokens or 0),
                error,
            ),
        )
    conn.close()


def list_session(session_id: str) -> list[dict]:
    init()
    conn = _conn()
    rows = conn.execute(
        "SELECT * FROM tool_calls WHERE session_id = ? ORDER BY id ASC", (session_id,)
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        out.append(
            {
                "id": r["id"],
                "ts": r["ts"],
                "tool_name": r["tool_name"],
                "args": json.loads(r["args_json"]),
                "response": r["response_json"],
                "latency_ms": r["latency_ms"],
                "prompt_tokens": r["prompt_tokens"],
                "completion_tokens": r["completion_tokens"],
                "error": r["error"],
            }
        )
    return out


def list_sessions() -> list[dict]:
    init()
    conn = _conn()
    rows = conn.execute(
        "SELECT session_id, COUNT(*) AS tool_calls, MAX(ts) AS last_ts FROM tool_calls GROUP BY session_id ORDER BY last_ts DESC LIMIT 100"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
