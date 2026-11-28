from fastapi.testclient import TestClient

from merchant.app.main import app

client = TestClient(app)


def test_categories_cover_200_products():
    data = client.get("/categories").json()["categories"]
    assert len(data) == 8
    assert sum(c["product_count"] for c in data) == 200


def test_search_hard_budget_filter():
    data = client.get("/products/search", params={"category": "espresso_machines", "max_price": 200, "limit": 100}).json()
    assert data["total"] > 0
    assert all(i["price"] <= 200 for i in data["items"])


def test_search_token_match_and_stock():
    data = client.get("/products/search", params={"q": "espresso machine?", "in_stock": True, "limit": 100}).json()
    assert data["total"] > 0
    assert all(i["stock"] > 0 for i in data["items"])


def test_search_min_rating():
    data = client.get("/products/search", params={"min_rating": 4.5, "limit": 100}).json()
    assert all((i["avg_rating"] or 0) >= 4.5 for i in data["items"])


def _first_ids(n=3):
    return [i["id"] for i in client.get("/products/search", params={"limit": n}).json()["items"]]


def test_product_detail_and_reviews():
    pid = _first_ids(1)[0]
    product = client.get(f"/products/{pid}").json()
    assert product["id"] == pid and product["attributes"]
    reviews = client.get(f"/products/{pid}/reviews").json()["items"]
    assert reviews and all(1 <= r["rating"] <= 5 for r in reviews)
    assert client.get("/products/999999").status_code == 404


def test_compare():
    ids = _first_ids(3)
    data = client.post("/products/compare", json={"product_ids": ids}).json()
    assert data["count"] == 3
    assert data["cheapest_id"] == min(data["items"], key=lambda p: p["price"])["id"]


def test_product_image_served():
    pid = _first_ids(1)[0]
    product = client.get(f"/products/{pid}").json()
    resp = client.get(product["image_url"])
    assert resp.status_code == 200
    assert "svg" in resp.headers["content-type"]
