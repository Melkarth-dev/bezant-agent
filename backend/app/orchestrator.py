import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

from agent.agent import root_agent

from . import fallback, tracing

APP_NAME = "shop-agent"
USER_ID = "web-user"

_session_service = None


def use_fallback() -> bool:
    if os.environ.get("FORCE_FALLBACK", "").lower() in ("1", "true", "yes"):
        return True
    has_key = bool(os.environ.get("GOOGLE_API_KEY") or os.environ.get("MISTRAL_API_KEY"))
    vertex = os.environ.get("GOOGLE_GENAI_USE_VERTEXAI", "").upper() == "TRUE"
    return not (has_key or vertex)


def get_session_service() -> DatabaseSessionService:
    global _session_service
    if _session_service is None:
        db_url = os.environ.get(
            "ADK_DATABASE_URL",
            "sqlite+aiosqlite:///" + str(REPO_ROOT / "data" / "sessions.db"),
        )
        if db_url.startswith("sqlite"):
            path = db_url.split("///")[-1]
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        _session_service = DatabaseSessionService(db_url=db_url)
    return _session_service


async def _adk_chat(session_id: str, message: str) -> dict:
    service = get_session_service()
    session = await service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
    if session is None:
        session = await service.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
    runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=service)
    content = types.Content(role="user", parts=[types.Part(text=message)])

    pending: dict[str, dict] = {}
    order: list[str] = []
    final_text = ""
    prompt_tokens = 0
    completion_tokens = 0

    async for event in runner.run_async(user_id=USER_ID, session_id=session_id, new_message=content):
        now = time.perf_counter()
        for fc in event.get_function_calls() or []:
            pending[fc.id] = {"tool_name": fc.name, "args": dict(fc.args or {}), "start": now, "error": None}
            order.append(fc.id)
        for fr in event.get_function_responses() or []:
            if fr.id in pending:
                call = pending[fr.id]
                call["latency_ms"] = round((now - call["start"]) * 1000, 1)
                call["response"] = fr.response
                if isinstance(fr.response, dict) and fr.response.get("error"):
                    call["error"] = str(fr.response["error"])[:500]
        usage = getattr(event, "usage_metadata", None)
        if usage is not None:
            prompt_tokens += getattr(usage, "prompt_token_count", 0) or 0
            completion_tokens += getattr(usage, "candidates_token_count", 0) or 0
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(part.text or "" for part in event.content.parts)

    tool_calls = []
    for call_id in order:
        call = pending[call_id]
        tracing.record(
            session_id,
            call["tool_name"],
            call["args"],
            call.get("response"),
            call.get("latency_ms", 0.0),
            error=call["error"],
        )
        tool_calls.append(
            {
                "tool_name": call["tool_name"],
                "args": call["args"],
                "latency_ms": call.get("latency_ms", 0.0),
                "error": call["error"],
            }
        )
    tracing.record(
        session_id,
        "session_summary",
        {"message": message},
        {"answer_chars": len(final_text)},
        0.0,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )
    return {
        "session_id": session_id,
        "answer": final_text,
        "tool_calls": tool_calls,
        "mode": "adk",
        "tokens": {"prompt": prompt_tokens, "completion": completion_tokens},
    }


async def chat(session_id: str, message: str) -> dict:
    if use_fallback():
        return await fallback.chat(session_id, message)
    return await _adk_chat(session_id, message)
