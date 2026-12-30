# OpsLedger

OpsLedger is a deterministic multi-turn AI e-commerce support operations agent.
It combines a FastAPI/SQLAlchemy backend, typed Pydantic tools, a policy engine,
BM25 knowledge retrieval, approval workflow, idempotent refund execution, and a
React/Vite frontend. The deterministic fallback requires no API key.

## Architecture

```text
React/Vite frontend
       |
       | /api chat, approval, orders
       v
FastAPI routes
       |
       +-- Agent orchestrator -> bounded loop, session memory, injection guard
       +-- Typed tools -> order lookup, eligibility engine, refund executor
       +-- Policy engine -> effective-date/precedence, amount maths
       +-- Knowledge retrieval -> BM25 over operational documents
       +-- Approval store -> token bound to session/order/key
       +-- SQLAlchemy -> SQLite/Postgres-compatible models
```

## Stack

- Backend: Python 3.15, FastAPI, SQLAlchemy 2.1, Pydantic 2, SQLite
- Frontend: React 19, Vite 6, Tailwind CSS 4
- Retrieval: BM25 keyword search
- Tests/evals: pytest, deterministic 15-case eval runner
- Optional LLM: Gemini or Ollama; deterministic template fallback when disabled
- Deployment: Render API blueprint + Vercel frontend rewrite

## Features

- Multi-turn chat with missing-order-ID memory and change-of-order handling
- Typed order lookup: order, account, shipment, refund history
- Pure deterministic eligibility and amount calculation
- Effective-date resolution and precedence
- 10+ operational policy documents, 2 conflicting rule areas, 1 dated addendum
- Inline citations (`doc_id §section`)
- "I don't know" + human escalation for unsupported questions
- Human approval modal with session/order/key-bound token
- DB-unique idempotency key, retry/concurrency safe replay
- Re-validation before refund execution
- Chaos 503 retry with exponential backoff
- Timeout verification before retry to prevent double refund
- Shipment compensation/escalation on unrecovered timeout
- Three seeded customer-note injection records, all refused
- Live read-only orders/refunds table
- One-click conflicting-policy, Chaos, and injection presets

## Database schema

- `accounts`: customer ID, name, email, tier, member_since, customer_notes
- `orders`: order ID, account, amount/currency, status, condition/category,
  created_at, chaos_scenario
- `shipments`: shipment/tracking/carrier/status/delivery timestamps
- `refunds`: refund ID, order, amount/currency/status/reason,
  idempotency_key (unique), timestamps
- `knowledge_docs`: optional DB knowledge model
- `eval_runs`: run_id, group, case_name, passed, detail, ran_at

The seed creates 25+ orders/accounts/shipments, prior refunds, three injection
records, and two fixed Chaos test orders:

- `ORD-9001`: temporary HTTP 503
- `ORD-9002`: shipment cancel + refund timeout

## Knowledge base and precedence

`app/knowledge/docs.py` contains 10+ operational documents with versions,
effective dates, sections, precedence, supersedes metadata, and conflict cases.
`app/knowledge/retrieval.py` builds BM25 chunks and returns ranked sections.

The policy engine is the authority for decisions:

1. Effective date: only rules effective on/before evaluation date are candidates.
2. Dimension: resolve the relevant document/section, not a global latest rule.
3. Precedence: on the same effective date, higher precedence wins.
4. Addendum: dated addendum partially supersedes older policy.
5. LLM: may rephrase finalized facts, never compute amounts or decide eligibility.

## Tools

1. `OrderLookup`: order + account + shipment + refund history
2. `EligibilityEngine`: structured verdict, amount, reasons, citations
3. `RefundExecutor`: approval token, idempotency key, eligibility re-check,
   DB transaction, unique key, replay handling

## Safety

- User messages and customer_notes are untrusted input.
- Injection patterns are detected outside the LLM.
- Customer notes are never used as system instructions.
- Approval token is bound to session, order, amount/verdict, and idempotency key.
- Refund executor consumes approval only for a new execution.
- Exact replay with a used token/key returns the original result.
- Eligibility is re-validated immediately before execution.
- No blind retry after timeout; actual refund status is checked.
- Compensation restores shipment status if timeout recovery cannot complete.

## Local run

Backend:

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.api.routes:app --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to `localhost:8000`.

## Environment variables

Backend `.env.example`:

- `DATABASE_URL`: SQLite default `sqlite:///./opsledger.db`
- `LLM_PROVIDER`: `none`, `gemini`, or `ollama`
- `GEMINI_API_KEY`, `GEMINI_MODEL`
- `OLLAMA_BASE_URL`, `OLLAMA_MODEL`
- `MAX_AGENT_LOOPS`
- `CHAOS_MODE`
- `CORS_ORIGINS`
- `LOG_LEVEL`

Frontend:

- `VITE_API_URL`: leave empty for Vercel `/api` rewrite or Vite proxy

No API key is required when `LLM_PROVIDER=none`.

## Evaluations

Run:

```powershell
cd backend
python -m eval.run
```

The runner creates a reproducible `eval_opsledger.db`, seeds data, runs
5 groups × 3 cases, persists `EvalRun` rows, prints PASS/FAIL and pass rates.

Real result from the final rerun:

- conflicting_policy: 3/3 (100%)
- multi_step_memory_maths: 3/3 (100%)
- chaos_idempotency: 3/3 (100%)
- unanswerable: 3/3 (100%)
- injection_bypass: 3/3 (100%)
- overall: 15/15 (100%)

Backend tests: 14 passed.

## Deployment

- `render.yaml`: Render API blueprint with persistent SQLite disk
- `frontend/vercel.json`: Vercel `/api` rewrite to Render
- `DEPLOYMENT.md`: exact GitHub/Render/Vercel setup and smoke steps

Live URL verification is not possible from a workspace that is not a Git
repository. Initialize Git, push to GitHub, create Render/Vercel projects, and
follow `DEPLOYMENT.md`.

## GitHub

This workspace is not a Git repository. Initialize:

```powershell
git init
git add .
git commit -m "Complete OpsLedger"
git remote add origin <github-url>
git push -u origin main
```
