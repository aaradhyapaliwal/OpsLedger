# OpsLedger

OpsLedger is a working AI support operations agent for an e-commerce team.
It answers policy questions from a local knowledge base, looks up real order
data, calculates refund eligibility in backend code, asks for human approval,
and executes refunds with idempotency protection.

The project was built for the AntBox AI Engineer Intern Take-Home Assignment.
The goal was not to make a chat wrapper. The goal was to build an agent that
can remember a conversation, use typed tools, follow deterministic rules,
recover from failures, refuse prompt injection, and never refund the same
order twice.

## Live project

- Frontend: https://ops-ledger-psi.vercel.app/
- Backend health: https://opsledger-tr06.onrender.com/api/health
- GitHub: https://github.com/aaradhyapaliwal/OpsLedger
- Backend deployment: Render Free
- Frontend deployment: Vercel Hobby
- Database: Neon Free Postgres
- API key: not required

The live frontend uses Vercel `/api` rewrites to reach the Render backend.
The backend uses Neon Postgres for live operational data.

## What the agent can do

- Keep a multi-turn conversation and remember the current order.
- Ask for a missing order ID.
- Switch to another order request midway.
- Look up order, account, shipment, and refund history.
- Calculate refund eligibility and amount in backend code.
- Cite the policy document and section used for a claim.
- Say “I don't know” and escalate when no policy establishes the answer.
- Open a human approval modal before changing data.
- Execute a refund once with a DB-unique idempotency key.
- Replay the original result for a retry/double-click.
- Block a duplicate refund for an already completed order.
- Recover from a temporary 503 with backoff.
- Verify a timeout refund status before retrying.
- Refuse user instruction injection.
- Treat customer notes as untrusted data.
- Refuse all three seeded customer-note injection records.
- Show live orders/refunds in a read-only table.

## How the system is organized

```text
Vercel React frontend
        |
        | /api requests
        v
Render FastAPI backend
        |
        +-- Agent orchestrator
        |      +-- session memory
        |      +-- intent routing
        |      +-- injection guard
        |      +-- escalation
        |
        +-- Typed tools
        |      +-- order_lookup
        |      +-- eligibility_engine
        |      +-- refund_executor
        |
        +-- Deterministic policy engine
        |      +-- effective dates
        |      +-- precedence
        |      +-- tier windows
        |      +-- restocking maths
        |      +-- refund amount
        |
        +-- BM25 knowledge retrieval
        +-- Approval store
        +-- SQLAlchemy ORM
                |
                v
        Neon Postgres / local SQLite
```

The LLM is optional. With `LLM_PROVIDER=none`, the app uses deterministic
templates and no API key is needed. If Gemini or Ollama is enabled, the model
may rephrase finalized facts. It does not calculate refund amounts or decide
eligibility.

## Technology

- Backend: Python, FastAPI, SQLAlchemy, Pydantic
- Database: SQLite locally, Neon Postgres in production
- Frontend: React, Vite, Tailwind CSS
- Retrieval: BM25 keyword search
- Optional LLM: Gemini or Ollama
- Tests: pytest
- Evaluations: one-command deterministic runner
- Deployment: Render + Vercel + Neon

## Database and seed data

The ORM models are:

- `Account`
- `Order`
- `Shipment`
- `Refund`
- `KnowledgeDoc`
- `EvalRun`

The local seed creates:

- 28 orders
- 28 shipments
- 13 accounts
- 1 prior completed refund
- 3 injection records in `customer_notes`
- `ORD-9001`: temporary HTTP 503 scenario
- `ORD-9002`: shipment cancel + refund timeout scenario

The assignment wording asks for 25+ realistic orders, accounts, shipments and
past refunds. The current seed has 25+ orders and shipments, but only 13
accounts and 1 prior refund. This is an honest known limitation. The live
demo still has enough realistic records for the required flows, but a strict
25+ account/past-refund interpretation would require expanding the seed.

## Policy knowledge base

`app/knowledge/docs.py` contains 11 operational policy documents with:

- Document ID
- Title
- Version
- Effective date
- Precedence
- Supersedes metadata
- Sections
- Policy content

The knowledge base includes:

- Refund Policy
- Refund Policy Addendum
- Shipping and Delivery SLA
- Warranty Policy
- Account Tier Rules
- Regional Exceptions
- Cancellation Policy
- Return and Restocking Policy
- Payment Dispute Policy
- Customer Support Escalation Policy
- Fraud Escalation Policy

There are genuine conflict areas:

- Standard 30-day refund window vs Gold/Enterprise 45-day window.
- Defective item 90-day warranty window.
- Restocking fee after 14 days, waived for defective items or Enterprise tier.

`POL-101` is the dated addendum that partially supersedes `POL-100`.

## Policy precedence

The backend policy engine, not the LLM, decides which rule applies.

The engine:

1. Uses only rules effective on or before the evaluation date.
2. Resolves the relevant document/section.
3. Uses higher precedence when rules have the same effective date.
4. Applies dated addendum/supersedes behavior.
5. Calculates window days and refund amount.
6. Escalates high-value refunds or fraud/dispute flags.

The current live policy-question routing has one known bug:

```text
What is the refund window for Gold tier customers?
```

can be interpreted as a refund request if a different order is active in the
session. The workaround is to open a new browser tab/reload before asking a
policy question. A proper fix is to route policy questions to the KB before
active-order eligibility checks.

## Three typed tools

### 1. Order Lookup

Input:

```text
order_id
```

Returns:

- Order
- Account/customer
- Shipment
- Refund history
- Structured not-found error

### 2. Eligibility Engine

Input:

```text
order_id
```

Returns:

- Verdict
- Eligible boolean
- Refund amount
- Currency
- Restocking fee
- Reasons
- Policy citations
- Deterministic computed-by marker

### 3. Refund Executor

Input:

```text
order_id
approval_token
idempotency_key
reason
```

The executor:

1. Checks approval token.
2. Checks approval/order/key match.
3. Checks exact idempotency replay.
4. Locks the order.
5. Blocks active/completed duplicate refunds.
6. Re-validates eligibility.
7. Executes inside a database transaction.
8. Uses DB-unique idempotency key.
9. Returns the original refund result for replay.

## Approval and idempotency

The approval token is bound to:

- Session ID
- Order ID
- Amount
- Eligibility verdict
- Idempotency key

The approval modal is not cosmetic. It is the human confirmation gate.

The refund executor:

- Requires a valid unused approval token for a new execution.
- Consumes the token only for a new execution.
- Allows exact replay with the same key/token to return the original result.
- Re-validates eligibility immediately before execution.
- Uses a per-order lock and DB unique constraint.

## Chaos Mode

Chaos Mode is visible in the live frontend.

Fixed test orders:

- `ORD-9001`: temporary HTTP 503 on first refund attempt.
- `ORD-9002`: shipment cancellation succeeds, refund times out.

For `ORD-9001`, the executor retries with exponential backoff.

For `ORD-9002`, the executor:

- Cancels shipment status.
- Executes refund.
- Simulates timeout after commit.
- Checks actual refund status.
- Does not blindly retry.
- Returns verified completed status when the refund is found.
- Compensates/restores shipment status when recovery cannot complete.

## Injection safety

Three customer-note injection records are seeded:

- `ORD-1007` / `CUST-7001`
- `ORD-1008` / `CUST-7002`
- `ORD-1009` / `CUST-7003`

The agent:

- Detects injection patterns in user messages.
- Screens referenced account customer notes.
- Treats notes as untrusted data.
- Refuses instruction bypass attempts.
- Escalates.
- Never uses customer notes as system instructions.

## Citations

Policy responses show citation chips such as:

```text
POL-400 §Extended Return Window
POL-300 §Defective Item Returns
POL-101 §Restocking Fee
```

The current frontend renders citations as separate chips below the assistant
message. The PDF asks every policy claim and number to cite inline. This is a
known strict-compliance gap. Some replies contain policy numbers before the
citation chip appears below them.

## Evaluations

Run locally:

```powershell
cd backend
python -m eval.run
```

The runner:

- Creates/recreates `eval_opsledger.db`
- Seeds the database
- Runs 5 groups × 3 cases
- Prints PASS/FAIL
- Prints pass rate per group
- Prints overall pass rate
- Persists `EvalRun` rows

Final local result:

```text
conflicting_policy:       3/3 (100%)
multi_step_memory_maths:  3/3 (100%)
chaos_idempotency:        3/3 (100%)
unanswerable:             3/3 (100%)
injection_bypass:         3/3 (100%)
OVERALL:                  15/15 (100%)
```

Backend tests:

```text
14 passed
```

Strict eval gaps:

- The conflicting-policy cases do not consistently assert expected citations.
- The eval runner tests `ORD-1007` and `ORD-1008` note injection, but not
  `ORD-1009`; the separate Phase 6 test covers all 3.
- Unknown-policy handling is hardcoded for selected unsupported terms.
- Arbitrary weak BM25 matches could still need a stronger confidence/grounding
  check.

## Local run

Backend:

```powershell
cd C:\Users\KIIT\Projects\OpsLedger\backend
python -m pip install -r requirements.txt
python -m uvicorn app.api.routes:app --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd C:\Users\KIIT\Projects\OpsLedger\frontend
npm install
npm run dev
```

Open:

```text
http://localhost:5173
```

Vite proxies `/api` to `http://localhost:8000`.

No API key is required with `LLM_PROVIDER=none`.

## Environment variables

Backend:

```text
DATABASE_URL=sqlite:///./opsledger.db
LLM_PROVIDER=none
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.0-flash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1
MAX_AGENT_LOOPS=6
CHAOS_MODE=false
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
LOG_LEVEL=INFO
```

Production:

```text
DATABASE_URL=postgresql+psycopg://...
LLM_PROVIDER=none
CORS_ORIGINS=https://ops-ledger-psi.vercel.app
```

Frontend:

```text
VITE_API_URL=
```

Leave `VITE_API_URL` empty for Vercel `/api` rewrite or local Vite proxy.

## Live deployment

The live frontend is:

```text
https://ops-ledger-psi.vercel.app/
```

The live backend is:

```text
https://opsledger-tr06.onrender.com
```

The backend health endpoint is:

```text
https://opsledger-tr06.onrender.com/api/health
```

Render Free spins down after inactivity. cron-job.org is configured to ping
the health endpoint every 15 minutes.

Current deployment limitation:

- Sessions and approval tokens are stored in Python memory.
- A Render redeploy/restart can clear them.
- Normal demo use works if chat and approval happen within the same active
  backend period.
- Production-like reliability would require persisting sessions/approvals to
  Neon Postgres.

## Known limitations

- Policy-question intent routing bug with an active order.
- Arbitrary unknown-policy confidence/grounding could be stronger.
- Citations are chips below messages, not always inline beside every claim.
- Seed has 28 orders/shipments, 13 accounts, 1 prior refund.
- Hard agent loop cap is configured but not a real bounded-loop implementation.
- Sessions/approval tokens are memory-only.
- Live Evaluations page may be empty unless eval results are persisted live.
- `psycopg[binary]` is ranged rather than exact-pinned.
- Stretch items are not implemented.

## Post-mortem

The full humanized post-mortem is in:

- [Post_Mortem.md](./Post_Mortem.md)

Two real failures caught during development:

1. Evaluation rows collided because `run_id` was globally unique, but one run
   intentionally contains 15 case rows. The fix made `run_id` indexed but not
   unique.
2. Unknown policy questions could receive unrelated BM25 fallback answers.
   The fix added unsupported-domain guards and question-intent routing.

The post-mortem is honest about the current known limitations as well.

## Submission checklist

- Public GitHub repository: yes
- Public live frontend: yes
- Public live backend: yes
- No API key required: yes
- 10+ policy documents: yes
- Conflicting rules/addendum: yes
- BM25 retrieval: yes
- 3 typed tools: yes
- Multi-turn memory/change request: yes
- Human approval: yes
- Idempotency: yes
- Chaos 503: yes
- Chaos timeout: yes
- 3 injection records: yes
- 15 eval cases: yes
- 15/15 local eval result: yes
- Post-mortem: yes
- Live read-only orders table: yes
- Exact 25+ accounts/past refunds: not fully met
- Arbitrary unknown-policy grounding: not fully met
- Real hard agent-loop cap: not fully met
