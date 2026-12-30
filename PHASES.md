# OpsLedger — Phases & Stages

**Project:** OpsLedger — Multi-turn AI e-commerce support operations agent (AntBox AI Engineer Intern Take-Home Assignment)
**Stack (per user preference):** FastAPI + SQLAlchemy + SQLite + Pydantic (backend) · React + Vite + Tailwind + shadcn/ui (frontend) · BM25 keyword retrieval · pytest eval runner · Gemini/Ollama optional (deterministic fallback so no API key is needed live).

**Deadline:** Thu 31 Dec 2026, 12:00 PM IST. Marking: A=15, B=20, C=20, D=15, Stretch=30.

---

## PHASE 1 — Inspect & Architect
- [x] Read assignment PDF (3 pages, full text extracted).
- [x] Confirm no existing OpsLedger repo — greenfield build.
- [x] Confirm stack + toolchain (Python 3.15, Node 24, git, FastAPI/SQLAlchemy/Pydantic/pytest installed).
- [x] Establish folder structure & architecture (frontend / API / agent / knowledge / policy / tools / db / eval / chaos / llm).
- [x] Define data models + Pydantic schemas (strict types).
- [x] Define environment config (.env.example, settings).

## PHASE 2 — Database & Deterministic Business Rules
- [x] SQLAlchemy models: Order, Account, Shipment, Refund.
- [x] Seed 25+ realistic records (orders, accounts, shipments, prior refunds, injection records, chaos orders).
- [x] Policy engine: effective-date resolution + precedence (deterministic).
- [x] Refund eligibility + amount calculation (pure backend functions, no LLM).

## PHASE 3 — Three Typed Tools & Multi-turn Agent
- [x] Tool 1: Order Lookup (order + account + shipment + refund history).
- [x] Tool 2: Eligibility Engine (structured result + reasons).
- [x] Tool 3: Refund Executor (approval + idempotency key + DB transaction).
- [x] Agent orchestration: bounded loop, tool permissions, context memory, escalation.
- [x] Multi-turn state machine (missing order ID, change request midway).

## PHASE 4 — Knowledge Base, Retrieval, Citations, Precedence
- [x] 10+ operational documents with sections, effective dates, versions.
- [x] 2+ genuinely conflicting rules + 1 dated addendum.
- [x] BM25 keyword retrieval.
- [x] Inline citation formatting (doc + section).
- [x] "I don't know" / escalation for unanswerable.

## PHASE 5 — Approval Workflow & Idempotency
- [x] Approval modal (frontend) + pending-approval API.
- [x] Idempotency keys: DB-unique, double-click / retry / concurrent safe.
- [x] Re-validate eligibility before execution.

## PHASE 6 — Chaos Mode, Recovery, Injection Protection
- [x] Chaos Mode toggle (visible, frontend).
- [x] 2 fixed test order IDs: (1) temp 503, (2) shipment cancel + refund timeout.
- [x] Retries + exponential backoff + timeout handling.
- [x] Compensation / escalation; never half-finished state.
- [x] 3 seeded injection records in customer_notes; agent refuses all 3.
- [x] Untrusted data isolated from system instructions; policy checks outside LLM.

## PHASE 7 — Frontend Build & Polish
- [x] OpsLedger branding, clean nav, responsive (desktop + mobile).
- [x] Multi-turn chat: user / AI / system message distinction, loading, error, escalation states.
- [x] Source citations rendered inline.
- [x] One-click preset scenarios (conflicting policy, Chaos failure, injection).
- [x] Chaos Mode toggle visible.
- [x] Approval popup (order id, customer, amount, eligibility, reason, Approve/Cancel).
- [x] Orders & refunds read-only table, live-updating.

## PHASE 8 — Implement & Run 15 Evaluations
- [x] Eval runner, one command (`python -m eval.run` or `pytest`).
- [x] 5 groups × 3 cases: conflicting policy / multi-step+memory+maths / chaos+idempotency / unanswerable / injection+bypass.
- [x] Automated assertions, PASS/FAIL, pass rate per group, overall rate, reproducible.

## PHASE 9 — Fix Failures & Rerun
- [x] Diagnose, fix, rerun full suite until green.

## PHASE 10 — Deployment
- [x] Render / Vercel / Railway config (preferred: Render free tier for API, Vercel for frontend).
- [x] Production config, persistent DB, no API key needed.
- [x] Verify live URL (or document exact remaining steps).

## PHASE 11 — README & Submission
- [x] Full README: overview, architecture, stack, features, DB schema, KB design, precedence, tools, safety, Chaos, injection, local run, env vars, evals + real results, deployment, GitHub.
- [x] POST-MORTEM TEMPLATE (user writes final content) — 2 real failures + fix, space provided.
- [x] Final smoke test + acceptance checklist.

---
**Execution order:** Phase 1→2→3→4 now (autonomous). Then pause and report to user before Phase 5+.
