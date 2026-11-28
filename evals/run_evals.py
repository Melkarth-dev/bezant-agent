import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

ID_RE = re.compile(r"id\s*[=:]\s*(\d+)")


def load_scenarios() -> list[dict]:
    data = json.loads((REPO_ROOT / "evals" / "scenarios.json").read_text())
    return data["scenarios"]


class Merchant:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def search(self, **params) -> dict:
        r = httpx.get(f"{self.base_url}/products/search", params=params, timeout=15)
        r.raise_for_status()
        return r.json()

    def get_product(self, pid: int) -> dict | None:
        r = httpx.get(f"{self.base_url}/products/{pid}", timeout=15)
        return r.json() if r.status_code == 200 else None

    def cheapest(self, category: str, budget: float | None) -> dict | None:
        params = {"category": category, "in_stock": True, "sort": "price_asc", "limit": 1}
        if budget is not None:
            params["max_price"] = budget
        items = self.search(**params)["items"]
        return items[0] if items else None


async def run_scenario_local(sc: dict) -> tuple[dict, list]:
    from backend.app import orchestrator, tracing

    sid = f"eval-{sc['id']}-{uuid.uuid4().hex[:8]}"
    result = await orchestrator.chat(sid, sc["query"])
    calls = [c for c in tracing.list_session(sid) if c["tool_name"] != "session_summary"]
    return result, calls


async def run_scenario_http(base_url: str, sc: dict) -> tuple[dict, list]:
    sid = f"eval-{sc['id']}-{uuid.uuid4().hex[:8]}"
    async with httpx.AsyncClient(base_url=base_url, timeout=180) as client:
        r = await client.post("/chat", json={"message": sc["query"], "session_id": sid})
        r.raise_for_status()
        result = r.json()
        tr = await client.get(f"/sessions/{sid}/trace")
        tr.raise_for_status()
        calls = [c for c in tr.json()["tool_calls"] if c["tool_name"] != "session_summary"]
    return result, calls


def score(sc: dict, answer: str, calls: list, merchant: Merchant) -> dict:
    ids = [int(x) for x in ID_RE.findall(answer)]
    budget = sc.get("budget")
    products: dict[int, dict] = {}
    unknown: list[int] = []
    for pid in dict.fromkeys(ids):
        product = merchant.get_product(pid)
        if product is None:
            unknown.append(pid)
        else:
            products[pid] = product

    notes: list[str] = []
    budget_ok = True
    if budget is not None:
        for pid, p in products.items():
            if p["price"] > budget:
                budget_ok = False
                notes.append(f"id={pid} over budget (€{p['price']:.2f} > €{budget:.2f})")
        if unknown:
            budget_ok = False
            notes.append(f"unknown product ids: {unknown}")

    gt = merchant.cheapest(sc["category"], budget)
    if sc["check"] == "cheapest_first":
        success = bool(ids) and gt is not None and ids[0] == gt["id"] and budget_ok
        if not success:
            notes.append(f"expected first id={gt['id'] if gt else None} (€{gt['price']:.2f})" if gt else "no ground truth")
    else:
        success = any(
            p["category"] == sc["category"] and (budget is None or p["price"] <= budget)
            for p in products.values()
        )
        if not success:
            notes.append("no suggested product matches category + budget")

    return {
        "id": sc["id"],
        "query": sc["query"],
        "check": sc["check"],
        "success": success,
        "budget_ok": budget_ok,
        "tool_calls": len(calls),
        "tools": [c["tool_name"] for c in calls],
        "suggested_ids": ids,
        "ground_truth_cheapest": {"id": gt["id"], "name": gt["name"], "price": gt["price"]} if gt else None,
        "notes": notes,
    }


def print_table(rows: list[dict]) -> None:
    header = f"{'scenario':<24} {'check':<14} {'ok':<3} {'budget':<7} {'calls':<5} first_id  gt_cheapest  notes"
    print(header)
    print("-" * len(header))
    for r in rows:
        first = r["suggested_ids"][0] if r["suggested_ids"] else "-"
        gt = r["ground_truth_cheapest"]["id"] if r["ground_truth_cheapest"] else "-"
        print(
            f"{r['id']:<24} {r['check']:<14} {'✓' if r['success'] else '✗':<3} "
            f"{'✓' if r['budget_ok'] else '✗':<7} {r['tool_calls']:<5} {str(first):<8} {str(gt):<12} {'; '.join(r['notes'])}"
        )
    n = len(rows)
    succ = sum(1 for r in rows if r["success"])
    viol = sum(1 for r in rows if not r["budget_ok"])
    avg_calls = sum(r["tool_calls"] for r in rows) / n if n else 0
    print("-" * len(header))
    print(f"success rate: {succ}/{n} ({100 * succ / n:.0f}%)  budget violations: {viol}  avg tool calls: {avg_calls:.1f}")


async def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--base-url", default=None, help="backend base URL, e.g. http://localhost:8002")
    mode.add_argument("--local", action="store_true", help="run fully in-process (merchant on ephemeral port, fallback orchestrator)")
    parser.add_argument("--merchant-url", default="http://localhost:8000")
    parser.add_argument("--out", default=str(REPO_ROOT / "results"))
    args = parser.parse_args()

    merchant_proc = None
    mcp_proc = None
    merchant_url = args.merchant_url
    trace_db = "/tmp/shop_agent_eval_tool_calls.db"
    if args.local:
        merchant_url = "http://127.0.0.1:8899"
        mcp_url = "http://127.0.0.1:8001/mcp"
        db_path = "/tmp/shop_agent_eval_merchant.db"
        from merchant.app.seed import seed

        seed(db_path=db_path, force=True)
        os.environ["MERCHANT_URL"] = merchant_url
        os.environ["MERCHANT_MCP_URL"] = mcp_url
        os.environ["TRACE_DB_PATH"] = trace_db
        os.environ.pop("FORCE_FALLBACK", None)
        merchant_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8899"],
            cwd=REPO_ROOT / "merchant",
            env={**os.environ, "SHOP_DB_PATH": db_path},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        mcp_proc = subprocess.Popen(
            [sys.executable, "-m", "mcp_server.server"],
            env={**os.environ, "MERCHANT_URL": merchant_url, "MCP_HOST": "127.0.0.1", "MCP_PORT": "8001"},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(60):
            try:
                if httpx.get(f"{merchant_url}/health", timeout=1).status_code == 200:
                    break
            except Exception:
                time.sleep(0.5)
        else:
            print("merchant failed to start", file=sys.stderr)
            return 2
        mcp_up = False
        for _ in range(40):
            try:
                r = httpx.post(
                    mcp_url,
                    json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "eval", "version": "0"}}},
                    headers={"Accept": "application/json, text/event-stream"},
                    timeout=2,
                )
                if r.status_code in (200, 202):
                    mcp_up = True
                    break
            except Exception:
                time.sleep(0.5)
        if not mcp_up:
            print("mcp server failed to start", file=sys.stderr)
            return 2

    try:
        merchant = Merchant(merchant_url)
        scenarios = load_scenarios()
        rows = []
        for sc in scenarios:
            result: dict = {}
            calls: list = []
            last_exc: Exception | None = None
            for attempt in range(3):
                try:
                    if args.local:
                        result, calls = await run_scenario_local(sc)
                    else:
                        result, calls = await run_scenario_http(args.base_url or "http://localhost:8002", sc)
                    last_exc = None
                    break
                except Exception as exc:
                    last_exc = exc
                    if attempt < 2:
                        await asyncio.sleep(10 * (attempt + 1))
            if last_exc is not None:
                result = {"answer": "", "mode": "error", "error": str(last_exc)[:300]}
                calls = []
            row = score(sc, result.get("answer", ""), calls, merchant)
            row["mode"] = result.get("mode", "http")
            if result.get("error"):
                row["notes"].append(f"error: {result['error']}")
            rows.append(row)
            print(f"ran {sc['id']}: success={row['success']} budget_ok={row['budget_ok']} calls={row['tool_calls']}")

        print()
        print_table(rows)

        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "mode": "local" if args.local else f"http:{args.base_url or 'http://localhost:8002'}",
            "summary": {
                "scenarios": len(rows),
                "success": sum(1 for r in rows if r["success"]),
                "budget_violations": sum(1 for r in rows if not r["budget_ok"]),
                "avg_tool_calls": round(sum(r["tool_calls"] for r in rows) / len(rows), 2) if rows else 0,
            },
            "results": rows,
        }
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        (out_dir / f"evals_{stamp}.json").write_text(json.dumps(payload, indent=2))
        (out_dir / "latest.json").write_text(json.dumps(payload, indent=2))
        print(f"\nresults written to {out_dir}/latest.json")

        violations = sum(1 for r in rows if not r["budget_ok"])
        failures = sum(1 for r in rows if not r["success"])
        return 1 if violations or failures else 0
    finally:
        if merchant_proc:
            merchant_proc.terminate()
        if mcp_proc:
            mcp_proc.terminate()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
