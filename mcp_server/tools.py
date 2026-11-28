import os

import httpx

DEFAULT_MERCHANT_URL = "http://localhost:8000"


def merchant_url() -> str:
    return os.environ.get("MERCHANT_URL", DEFAULT_MERCHANT_URL).rstrip("/")


async def _get(path: str, params: dict | None = None):
    async with httpx.AsyncClient(base_url=merchant_url(), timeout=15.0) as client:
        resp = await client.get(path, params=params)
        resp.raise_for_status()
        return resp.json()


async def _post(path: str, payload: dict):
    async with httpx.AsyncClient(base_url=merchant_url(), timeout=15.0) as client:
        resp = await client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()


def _apply_budget(items: list[dict], max_price: float | None) -> list[dict]:
    if max_price is None:
        return items
    return [p for p in items if p["price"] <= max_price]


async def search_catalog(
    query: str = "",
    category: str | None = None,
    max_price: float | None = None,
    min_price: float | None = None,
    min_rating: float | None = None,
    in_stock_only: bool = True,
    sort: str = "rating_desc",
    limit: int = 10,
) -> dict:
    params = {
        "q": query or None,
        "category": category,
        "min_price": min_price,
        "max_price": max_price,
        "min_rating": min_rating,
        "in_stock": in_stock_only,
        "sort": sort if sort in ("price_asc", "price_desc", "rating_desc", "name") else "rating_desc",
        "limit": max(1, min(int(limit), 20)),
    }
    data = await _get("/products/search", params={k: v for k, v in params.items() if v is not None})
    items = _apply_budget(data["items"], max_price)
    return {
        "items": items,
        "total": len(items),
        "filters": {
            "query": query,
            "category": category,
            "max_price": max_price,
            "min_price": min_price,
            "min_rating": min_rating,
            "in_stock_only": in_stock_only,
            "sort": params["sort"],
        },
        "budget_enforced_in_code": max_price is not None,
    }


async def get_product_details(product_id: int, review_limit: int = 5) -> dict:
    try:
        product = await _get(f"/products/{product_id}")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            return {"error": "product not found", "product_id": product_id}
        raise
    reviews = await _get(f"/products/{product_id}/reviews", params={"limit": review_limit})
    return {**product, "reviews_sample": reviews["items"]}


async def compare_prices(product_ids: list[int], budget: float | None = None) -> dict:
    ids = [int(i) for i in product_ids][:10]
    try:
        data = await _post("/products/compare", {"product_ids": ids})
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            return {"error": "none of the product ids exist", "product_ids": ids}
        raise
    items = data["items"]
    if budget is not None:
        eligible = [p for p in items if p["price"] <= budget]
        excluded = [
            {"id": p["id"], "name": p["name"], "price": p["price"], "reason": "over budget"}
            for p in items
            if p["price"] > budget
        ]
    else:
        eligible, excluded = items, []
    cheapest = min(eligible, key=lambda p: p["price"])["id"] if eligible else None
    return {
        "items": eligible,
        "excluded_over_budget": excluded,
        "cheapest_id": cheapest,
        "budget": budget,
        "budget_enforced_in_code": budget is not None,
    }
