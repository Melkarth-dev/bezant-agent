# Shop-agent: Agentic Commerce Sandbox

**Bezant** — *the gold standard for agentic commerce.* An agentic commerce sandbox: Google ADK, MCP, UCP, and AP2

A public demo of **agentic commerce**: a user describes what they want to buy in natural
language, a multi-agent system searches a **mock merchant's** catalog via MCP tools, weighs
prices/reviews, and returns ranked, budget-compliant product suggestions — with a full
tool-call trace ("why this recommendation?") for every answer.

This repo currently implements **Month 1 (walking skeleton)** of the build plan; months 2–6
are sketched at the bottom.

## Architecture (MVP)

```
[User: chat] -> [ADK orchestrator agent (backend, FastAPI)]
                   |-- MCP tool: search_catalog      --\
                   |-- MCP tool: get_product_details    +--> [MCP server (FastMCP, streamable HTTP)]
                   |-- MCP tool: compare_prices      --/         |
                                                                      v
                                                        [Mock merchant API (FastAPI + SQLite)]
```

- `merchant/` — our own mock merchant: FastAPI + SQLite, 200 products across 8 categories,
  seeded reviews, generated SVG product images. REST: search/filter, details, reviews, compare.
- `mcp_server/` — FastMCP server exposing `search_catalog`, `get_product_details`,
  `compare_prices` over streamable HTTP (`/mcp`). **Budget limits are hard-filtered in code**
  here, before results ever reach the model.
- `agent/` — Google ADK `LlmAgent` orchestrator (`adk web`-compatible) wired to the MCP toolset.
- `backend/` — FastAPI service that runs the ADK agent (ADK session state in a database,
  SQLite locally / Postgres on Neon-Supabase in prod via `ADK_DATABASE_URL`), logs every tool
  call (input, output, latency, tokens) to a `tool_calls` table, and serves the trace view.
- `evals/` — scripted shopping scenarios with ground truth computed from the catalog, plus a
  CLI runner that prints a score table.

## Hard guardrails

- **Budget limits are enforced in code**, not just prompted: `max_price` is applied in SQL and
  re-filtered in the MCP tool layer; `compare_prices(budget=...)` hard-excludes over-budget items.
  The eval harness fails the run on any budget violation.
- **No purchase without explicit user confirmation** — this MVP has no checkout at all; the
  agent is instructed it can only recommend, never buy. (UCP checkout + mock AP2 payment rail
  with a confirmation step are Month 4.)
- **Mock payment rail only** — no real payment provider is ever contacted.
- **Mock merchant only** — no crawling of real e-commerce sites.
- **Full tool-call trace** per session: `GET /sessions/{id}/trace` (JSON) and
  `GET /trace/{id}` (HTML "why this recommendation" view).

## Quickstart

One command for the full stack:

```bash
docker compose up --build
# merchant API : http://localhost:8000  (docs at /docs)
# MCP server   : http://localhost:8001/mcp
# agent backend: http://localhost:8002  (docs at /docs)
```

Chat with the agent:

```bash
curl -s -X POST http://localhost:8002/chat \
  -H 'Content-Type: application/json' \
  -d '{"message": "Find me an espresso machine under €200"}'
```

Inspect the tool-call trace for the returned session:

```bash
curl -s http://localhost:8002/sessions/<session_id>/trace        # JSON
# or open http://localhost:8002/trace/<session_id> in a browser   # "why this recommendation"
```

ADK dev UI (optional profile) for clicking through the agent graph:

```bash
docker compose --profile dev-ui up adk-web   # http://localhost:8080
```

### Without Docker

```bash
uv venv .venv && uv pip install -r requirements-dev.txt
cd merchant && python -m app.seed && python -m uvicorn app.main:app --port 8000 &
python -m mcp_server.server &                                  # from repo root, port 8001
FORCE_FALLBACK=1 python -m uvicorn backend.app.main:app --port 8002 &
```

### LLM configuration

The backend uses Google ADK when an LLM key is set (server-side only). Default backend is
Gemini (`GOOGLE_API_KEY`, `SHOP_AGENT_MODEL` selects the model, default `gemini-3.8-flash`).
**Mistral (or any LiteLLM provider) works too** — this is the Month 3 benchmark path:

```bash
export SHOP_AGENT_BACKEND=litellm
export SHOP_AGENT_MODEL=mistral/mistral-large-latest   # any litellm model id
export MISTRAL_API_KEY=...
```

(`SHOP_AGENT_BACKEND=litellm` is optional if the model id already has a provider prefix like
`mistral/`.) Without any key — e.g. in CI or offline dev — it runs a deterministic fallback
orchestrator (`FORCE_FALLBACK=1`) that calls the **same** MCP tool functions, so the budget
guardrails, tracing, and evals all still execute. Set `ADK_DATABASE_URL=postgresql+asyncpg://...`
to store ADK sessions on Neon/Supabase.

## Evals

```bash
python evals/run_evals.py --local                                  # fully offline, in-process
python evals/run_evals.py --base-url http://localhost:8002 \
     --merchant-url http://localhost:8000                         # against the running stack
```

15 scripted scenarios with ground truth from the catalog (e.g. "cheapest X under budget B").
Metrics per scenario: **success** (valid product matching constraints), **budget compliance**
(never above budget), **tool-call count**. The runner prints a score table, exits non-zero on
any budget violation or failure, and writes JSON to `results/latest.json` (published to the
repo by the GitHub Actions eval workflow).

In CI the eval workflow uses the real Gemini model when the `GOOGLE_API_KEY` **repository
secret** is set (Settings → Secrets and variables → Actions); without the secret it runs the
deterministic offline fallback orchestrator, so the workflow needs no secrets to pass.

Latest local run (fallback orchestrator): **15/15 success (100%), 0 budget violations, 1.9 avg tool calls**.

## Tests

```bash
python -m pytest tests -q
```

Covers the merchant API (incl. hard budget filter), the MCP tool layer (budget enforcement in
code), the fallback orchestrator + trace, and scenario ground-truth validity.

## Repo layout

```
merchant/     mock merchant API (FastAPI + SQLite, seed script, Dockerfile)
mcp_server/   FastMCP tools wrapping the merchant (streamable HTTP)
agent/        ADK orchestrator agent (root_agent, adk web compatible)
backend/      FastAPI agent backend + tool_calls trace store + trace views
evals/        scenarios.json + run_evals.py (score table, JSON results)
tests/        pytest suite
results/      eval output (latest.json)
docker-compose.yml
```

## Roadmap (months 2–6)

- **Month 2:** requirement "grilling" agent (budget/use-case questions before searching) via A2A;
  React frontend with A2UI generative widgets (product cards, comparison tables); photo search.
- **Month 3:** reviews agent affecting rankings; full eval harness (30–50 scenarios, all metrics);
  Gemini vs Mistral benchmark runs; public repo + Cloud Run deployment.
- **Month 4 (stretch):** UCP discovery/checkout endpoints on the merchant; AP2 authorization
  handshake against a **mock** payment rail, behind the explicit-confirmation guardrail.
- **Months 5–6:** polish, write-ups (build log, eval results, protocol gotchas), submission to
  Google's agentic-commerce community samples.
