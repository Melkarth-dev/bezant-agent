import asyncio

from mcp_server import tools


def run(coro):
    return asyncio.run(coro)


def test_search_catalog_enforces_budget_in_code(merchant_url):
    res = run(tools.search_catalog(category="headphones", max_price=100, in_stock_only=True, limit=20))
    assert res["total"] > 0
    assert all(i["price"] <= 100 for i in res["items"])
    assert res["budget_enforced_in_code"] is True


def test_search_without_budget_can_return_pricier_items(merchant_url):
    res = run(tools.search_catalog(category="headphones", in_stock_only=True, sort="price_desc", limit=20))
    assert res["total"] > 0
    assert max(i["price"] for i in res["items"]) > 100
    assert res["budget_enforced_in_code"] is False


def test_compare_prices_hard_excludes_over_budget(merchant_url):
    items = run(tools.search_catalog(category="espresso_machines", in_stock_only=True, sort="price_desc", limit=5))["items"]
    ids = [i["id"] for i in items]
    budget = items[-1]["price"]
    res = run(tools.compare_prices(ids, budget=budget))
    assert res["items"]
    assert all(i["price"] <= budget for i in res["items"])
    assert res["excluded_over_budget"]
    assert res["cheapest_id"] == min(res["items"], key=lambda p: p["price"])["id"]


def test_get_product_details_unknown_id(merchant_url):
    res = run(tools.get_product_details(999999))
    assert res.get("error") == "product not found"


def test_get_product_details_includes_reviews(merchant_url):
    pid = run(tools.search_catalog(category="desk_lamps", in_stock_only=True, limit=1))["items"][0]["id"]
    res = run(tools.get_product_details(pid))
    assert res["id"] == pid
    assert "reviews_sample" in res
