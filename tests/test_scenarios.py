import json
from pathlib import Path

import httpx

SCENARIOS = json.loads((Path(__file__).resolve().parents[1] / "evals" / "scenarios.json").read_text())["scenarios"]


def test_at_least_10_scenarios():
    assert len(SCENARIOS) >= 10


def test_every_scenario_has_ground_truth(merchant_url):
    for sc in SCENARIOS:
        params = {"category": sc["category"], "in_stock": True, "sort": "price_asc", "limit": 1}
        if sc.get("budget"):
            params["max_price"] = sc["budget"]
        items = httpx.get(f"{merchant_url}/products/search", params=params, timeout=10).json()["items"]
        assert items, f"scenario {sc['id']} has no in-stock ground truth within budget"
