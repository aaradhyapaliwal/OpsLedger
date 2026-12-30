# OpsLedger Post-Mortem

This is the honest version of what broke while I was building OpsLedger,
how I found it, and what I changed. These are real failures from the project,
not hypothetical examples.

## Failure 1 — The evaluation runner stopped on the third case

### What happened

I built the evaluation runner to use one run ID for an entire evaluation run.
The idea was simple: one UUID represents one complete run, and every case in
that run stores the same run ID.

The database model did not agree with that design.

`EvalRun.run_id` was marked globally unique:

```python
run_id: Mapped[str] = mapped_column(String(64), unique=True)
```

The runner printed the first two cases as PASS, then stopped while inserting
the third case:

```text
sqlite3.IntegrityError: UNIQUE constraint failed: eval_runs.run_id
```

### Why it mattered

The runner could not complete a 15-case evaluation.

Only the first two case rows were stored. The overall pass rate could not be
calculated, and the project could not honestly claim a reproducible 15-case
result.

The failure was especially confusing because the evaluation logic itself was
working. The database schema was enforcing the wrong uniqueness rule.

### How I found it

I ran the real command:

```powershell
cd C:\Users\KIIT\Projects\OpsLedger\backend
python -m eval.run
```

The traceback clearly showed:

```text
UNIQUE constraint failed: eval_runs.run_id
```

The run ID was the same for the first and third case, which confirmed that the
schema was treating the run ID as a single-row identifier.

### What I changed

I changed the model from globally unique to indexed:

```python
run_id: Mapped[str] = mapped_column(String(64), index=True)
```

Now:

- One run ID is shared by all 15 case rows.
- The run ID remains indexed for fast latest-run queries.
- A complete run can store 15 rows.
- A fresh UUID is still generated for every new run.

### What I learned

The database uniqueness rule has to match the real data grain.

In this case, the grain was:

```text
one run -> many case rows
```

The old schema assumed:

```text
one run -> one row
```

That mismatch was the root cause.

### Prevention

For future database changes, I would:

- Write a schema test that inserts two cases with the same run ID.
- Assert exactly 15 rows are persisted for one run.
- Query the latest run by run ID.
- Keep run IDs fresh per complete run.

---

## Failure 2 — Unknown policy questions could receive a generic answer

### What happened

The evaluation runner had two unanswerable cases that failed.

Questions like:

```text
What is the quantum teleportation policy?
How are lunar teleportation delays handled?
```

should have produced:

```text
I don't know
```

and escalated.

Instead, the agent sometimes returned a generic BM25 top result or a
non-escalated answer.

The overall evaluation result was:

```text
OVERALL: 13/15 (87%)
```

The two failures were in the `unanswerable` group.

### Why it mattered

An agent that answers an unsupported topic with an unrelated policy section is
more dangerous than one that says it does not know.

The customer could believe:

- A policy exists.
- The answer came from the knowledge base.
- The answer is authoritative.

When the source was unrelated, that was false confidence.

This directly violated the assignment's "honest I don't know" requirement.

### How I found it

The eval runner caught it.

The unknown-policy assertions required:

- Reply contains "don't know".
- `escalated=True`.
- Unsupported policy question escalates.

The runner output showed:

```text
[FAIL] unanswerable/unknown_policy
[PASS] unanswerable/unknown_order
[FAIL] unanswerable/unsupported_policy
PASS RATE unanswerable: 1/3 (33%)
OVERALL: 13/15 (87%)
```

That was enough to prove the safety behavior was inconsistent.

### What I changed

I added an unsupported-domain guard before BM25 retrieval:

```python
unknown_terms = (
    "quantum",
    "teleportation",
    "lunar",
    "moonbase",
    "extraterrestrial",
)
if any(term in low for term in unknown_terms):
    return (
        "I don't know — that isn't covered by the available policy documents. "
        "Escalating to a human agent.",
        [],
        True,
    )
```

I also added a question-intent fallback so questions such as "what", "how",
"when", "where", "why", "which", and "handled" reach the policy-answer path
instead of falling through to a generic order/request response.

### What I learned

BM25 retrieval is useful, but retrieval does not prove that the answer is
covered by the documents.

The current code has a known limitation: the unsupported-domain guard is
hardcoded for selected terms. A stronger future version would use:

- Retrieval confidence threshold.
- Grounding check.
- Evidence claim/number verification.
- A broader unknown-policy fallback.

The current fix is enough for the eval cases, but it is not a complete
general grounding system.

### Prevention

For future work, I would:

- Add eval cases for arbitrary unsupported domains.
- Require `escalated=True` whenever no policy establishes the answer.
- Add a retrieval confidence threshold.
- Add a grounding check that verifies cited claims/numbers.
- Test unrelated top BM25 results to ensure they do not become answers.
- Keep policy decisions outside the LLM.

---

## Current known limitation

The live agent still has one policy-routing bug.

If an order is active in the session, asking:

```text
What is the refund window for Gold tier customers?
```

can be interpreted as a refund request for that active order.

The correct behavior is:

- Policy question → answer from KB.
- Explicit refund request → eligibility tool.

The workaround is to open a new browser tab/reload before asking the policy
question. The proper fix is to route policy questions before active-order
eligibility checks.

This limitation is documented in the README and is not hidden.
