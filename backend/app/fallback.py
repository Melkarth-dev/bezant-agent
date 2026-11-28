import re
import time

from mcp_server import tools as mcp_tools

from . import tracing

CATEGORY_KEYWORDS = {
    "espresso": "espresso_machines",
    "coffee": "espresso_machines",
    "headphone": "headphones",
    "earbud": "headphones",
    "keyboard": "mechanical_keyboards",
    "lamp": "desk_lamps",
    "vacuum": "robot_vacuums",
    "blender": "blenders",
    "monitor": "monitors",
    "backpack": "backpacks",
    "bag": "backpacks",
}

BUDGET_RE = re.compile(
    r"(?:under|below|up to|max(?:imum)?|budget(?:\s+of)?|less than|no more than)\s*(?:€|eur\s*|euro?s?\s*)?(\d+(?:[.,]\d+)?)"
    r"|€\s*(\d+(?:[.,]\d+)?)"
    r"|(?:eur|euro?s?)\s*(\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)


def parse_budget(text: str) -> float | None:
    match = BUDGET_RE.search(text)
    if not match:
        return None
    for group in match.groups():
        if group:
            return float(group.replace(",", "."))
    return None


def parse_category(text: str) -> str | None:
    lowered = text.lower()
    for keyword, category in CATEGORY_KEYWORDS.items():
        if keyword in lowered:
            return category
    return None


def _clean_query(message: str) -> str:
    cleaned = re.sub(r"[^\w\s€]", " ", message)
    cleaned = BUDGET_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\b(under|below|up to|budget|eur|euro?s?|€|find|me|get|i|need|want|please|a|an|the|my|cheapest|best|good|great|value|top|recommend|show|looking|what|is|are|you|have|in|stock|do|does|any|sell|with|for|of|and|or|that|this|there|can|could|one|some|something|give|us)\b", " ", cleaned, flags=re.IGNORECASE)
    return " ".join(cleaned.split())


async def chat(session_id: str, message: str) -> dict:
    budget = parse_budget(message)
    category = parse_category(message)
    query = _clean_query(message) or message
    cheapest = "cheapest" in message.lower()
    sort = "price_asc" if cheapest else "rating_desc"

    tool_calls = []

    start = time.perf_counter()
    search_args = {
        "query": query,
        "category": category,
        "max_price": budget,
        "in_stock_only": True,
        "sort": sort,
        "limit": 8,
    }
    search_res = await mcp_tools.search_catalog(**search_args)
    latency = (time.perf_counter() - start) * 1000
    tracing.record(session_id, "search_catalog", search_args, search_res, latency)
    tool_calls.append({"tool_name": "search_catalog", "args": search_args, "latency_ms": round(latency, 1), "error": None})

    items = search_res["items"]
    ranked = items
    if len(items) >= 2:
        compare_args = {"product_ids": [p["id"] for p in items[:3]], "budget": budget}
        start = time.perf_counter()
        compare_res = await mcp_tools.compare_prices(**compare_args)
        latency = (time.perf_counter() - start) * 1000
        tracing.record(session_id, "compare_prices", compare_args, compare_res, latency)
        tool_calls.append({"tool_name": "compare_prices", "args": compare_args, "latency_ms": round(latency, 1), "error": None})
        ranked = compare_res["items"]

    if not ranked:
        answer = (
            f"Sorry, I couldn't find any in-stock products matching \"{message}\""
            + (f" within your €{budget:.0f} budget." if budget else ".")
            + " Try a higher budget or a different category."
        )
    else:
        lines = []
        for n, p in enumerate(ranked[:5], start=1):
            rating = f"avg rating {p['avg_rating']:.1f}/5 ({p['review_count']} reviews)" if p.get("avg_rating") else "no reviews yet"
            lines.append(f"{n}. {p['name']} — €{p['price']:.2f} — id={p['id']} — {rating}, {p['stock']} in stock")
        budget_line = (
            f"All recommendations are within your €{budget:.2f} budget."
            if budget
            else "No budget was stated, so prices are shown for each option."
        )
        answer = "Here are my recommendations:\n" + "\n".join(lines) + "\n" + budget_line

    return {"session_id": session_id, "answer": answer, "tool_calls": tool_calls, "mode": "fallback"}
