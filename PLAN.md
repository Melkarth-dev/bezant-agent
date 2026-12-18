# Bezant — build plan & task list

**Bezant** — *the gold standard for agentic commerce.* An agentic commerce sandbox: Google ADK, MCP, UCP, and AP2.

Status: **Month 1 done** (walking skeleton, CI green, evals 15/15 with 0 budget violations).
Work happens on branches off `main` with PRs; the `evals` GitHub Actions workflow runs on every PR.

## Month 1 — walking skeleton ✅

- [x] Mock merchant REST API (FastAPI + SQLite, seeded catalog of ~180 products with reviews/attributes) — `merchant/`
- [x] MCP tool server exposing `search_catalog` / `get_product_details` / `compare_prices` with **hard budget filters** — `mcp_server/`
- [x] ADK `LlmAgent` orchestrator (Gemini default; Mistral/LiteLLM via `SHOP_AGENT_BACKEND=litellm`) — `agent/`
- [x] FastAPI backend: `POST /chat`, `GET /trace/{session_id}` (HTML tool-call trace), deterministic offline fallback when no LLM key — `backend/`
- [x] Eval harness: 15 scenarios with ground truth, metrics = success / budget compliance / tool-call count; writes `results/latest.json` — `evals/`
- [x] pytest suite (16 tests), docker-compose (merchant + mcp + backend + optional adk-web), CI workflow with optional `GOOGLE_API_KEY` / `MISTRAL_API_KEY` secrets

## Month 2 — grilling agent + real frontend

- [ ] "Grilling" sub-agent (ADK, via A2A) that asks budget / use-case / preference questions **before** searching; orchestrator delegates to it first
- [ ] React frontend with **A2UI** generative widgets (product cards, comparison tables) rendering agent output
- [ ] Photo search: image → embedding → catalog match (extend merchant + MCP with `search_by_image`)
- [ ] Session memory across turns (ADK session service on Postgres via `ADK_DATABASE_URL`, e.g. Neon/Supabase)

## Month 3 — reviews, full evals, benchmark, deploy

- [ ] Reviews agent whose analysis affects ranking (weights configurable); MCP `search_reviews` / `summarize_reviews`
- [ ] Expand eval harness to 30–50 scenarios, all metrics; publish results on the public repo (CI already writes `results/latest.json` on `main`)
- [ ] Gemini vs Mistral benchmark runs (same scenarios, both backends; compare success/latency/tool-call count) — infra ready via `SHOP_AGENT_BACKEND=litellm` + `MISTRAL_API_KEY` secret + `workflow_dispatch` input `agent_backend`
- [ ] Deploy backend to Cloud Run (secrets via Secret Manager), frontend to Firebase Hosting or Cloud Run

## Month 4 (stretch) — UCP/AP2 checkout

- [ ] UCP discovery + checkout endpoints on the merchant (spec-compliant JSON)
- [ ] AP2 authorization handshake against a **mock** payment rail, behind the explicit-confirmation guardrail (no real charges ever)

## Months 5–6 — polish & submission

- [ ] Build log, eval write-ups, protocol gotchas (MCP/ADK/UCP/AP2)
- [ ] Record demo video; submit to Google's agentic-commerce community samples

## Conventions

- Branch: `vibe/<short-slug>`; PR into `main` (draft until CI green).
- CI must pass: `evals` workflow (pytest + eval scenarios; real LLM when secrets are set, offline fallback otherwise).
- Never commit secrets or runtime state (`.env`, `agent/.adk/`, `/data/`, timestamped `results/evals_*.json` are gitignored).
- Hard rule: the agent may never exceed the user's budget or check out without explicit confirmation — enforced in `mcp_server/tools.py` filters and the backend.
