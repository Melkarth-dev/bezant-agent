# AGENTS.md — how to work on this repo (for coding agents, incl. Mistral Vibe)

Bezant is a normal public repo (`Melkarth-dev/bezant-agent`). Clone it, create a branch
(`vibe/<slug>`), work, push, open a PR into `main`. CI (`evals` workflow) must pass.

## Setup (Python 3.12+)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .\ .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env   # put GOOGLE_API_KEY / MISTRAL_API_KEY in .env (gitignored, never commit)
```

## Run (no Docker, three terminals from repo root)

```bash
cd merchant && python -m app.seed && python -m uvicorn app.main:app --port 8000
MERCHANT_URL=http://localhost:8000 python -m mcp_server.server          # port 8001
MERCHANT_MCP_URL=http://localhost:8001/mcp adk web --port 8080 agent   # UI: http://localhost:8080
# or all-in-one: docker compose --profile dev-ui up --build
```

Backend API alone: `python -m uvicorn backend.app.main:app --port 8002`
→ `POST /chat {"session_id": "s1", "message": "..."}`, HTML trace at `GET /trace/{session_id}`.
Set `FORCE_FALLBACK=1` to run without any LLM key (deterministic orchestrator, same MCP tools).

## Verify

```bash
python -m pytest tests -q                  # 16 tests
python evals/run_evals.py --local          # 15 scenarios; real LLM if a key is set, else fallback
```

## Model backends

- Default: Gemini (`GOOGLE_API_KEY`, `SHOP_AGENT_MODEL`, default `gemini-3.8-flash`)
- Mistral/LiteLLM: `SHOP_AGENT_BACKEND=litellm`, `SHOP_AGENT_MODEL=mistral/mistral-large-latest`, `MISTRAL_API_KEY`
- CI: secrets `GOOGLE_API_KEY` / `MISTRAL_API_KEY` (repo secrets), repo variable `SHOP_AGENT_MODEL`,
  and `workflow_dispatch` input `agent_backend` on the `evals` workflow.

## Layout

- `merchant/` mock store REST API (SQLite) · `mcp_server/` MCP tools (hard budget filters) ·
  `agent/` ADK orchestrator · `backend/` FastAPI chat + trace · `evals/` scenarios + runner ·
  `tests/` pytest · `.github/workflows/evals.yml` CI · `results/` eval output · `PLAN.md` task list

## Rules

- Never commit secrets, `.env`, `agent/.adk/`, `/data/`, or timestamped `results/evals_*.json`.
- Budget guardrail and explicit-confirmation-before-checkout are hard requirements; keep them in
  `mcp_server/tools.py` and the backend, and covered by tests.
- Update `README.md` and `PLAN.md` when you change behavior or finish tasks.
