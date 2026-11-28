import asyncio
import re

import httpx


def test_fallback_chat_respects_budget_and_traces(merchant_url):
    from backend.app import orchestrator, tracing

    sid = "test-session-espresso"
    result = asyncio.run(orchestrator.chat(sid, "Find me an espresso machine under €200"))
    assert result["mode"] == "fallback"
    ids = [int(x) for x in re.findall(r"id\s*[=:]\s*(\d+)", result["answer"])]
    assert ids, "answer must contain id=<n> tokens"
    for pid in ids:
        product = httpx.get(f"{merchant_url}/products/{pid}", timeout=10).json()
        assert product["price"] <= 200
        assert product["category"] == "espresso_machines"
    calls = [c for c in tracing.list_session(sid) if c["tool_name"] != "session_summary"]
    assert calls
    assert any(c["tool_name"] == "search_catalog" for c in calls)
    assert all(c["latency_ms"] >= 0 for c in calls)


def test_fallback_chat_cheapest_first(merchant_url):
    from backend.app import orchestrator

    result = asyncio.run(orchestrator.chat("test-session-cheapest", "What is the cheapest headphones you have in stock?"))
    ids = [int(x) for x in re.findall(r"id\s*[=:]\s*(\d+)", result["answer"])]
    assert ids
    cheapest = httpx.get(
        f"{merchant_url}/products/search",
        params={"category": "headphones", "in_stock": True, "sort": "price_asc", "limit": 1},
        timeout=10,
    ).json()["items"][0]
    assert ids[0] == cheapest["id"]
