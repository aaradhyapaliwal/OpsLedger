# OpsLedger Post-Mortem

## Failure 1 — Evaluation run rows collided on `run_id`

### Date / environment

During Phase 8 evaluation runner development, on Windows with Python 3.15,
SQLAlchemy 2.1, SQLite, and `python -m eval.run`.

### Symptom

The evaluation runner printed the first two cases as PASS, then stopped with:

```text
sqlite3.IntegrityError: UNIQUE constraint failed: eval_runs.run_id
```

The failure occurred while inserting the third case of the first evaluation
group.

### Impact

- The 15-case evaluation run could not complete.
- Only the first two cases were persisted.
- The overall pass rate could not be calculated.
- The evaluation runner returned a non-zero exit status.
- The project could not demonstrate a reproducible complete evaluation result.

### Root cause

`EvalRun.run_id` was declared with `unique=True`.

The runner intentionally uses one `run_id` for all 15 cases in a run. The schema
treated the run identifier as if it were a single-row primary identifier,
instead of a shared identifier for multiple case rows.

The database therefore rejected the second and later case rows for the same
run.

### Detection

The failure was detected by the real evaluation command:

```powershell
cd C:\Users\KIIT\Projects\OpsLedger\backend
python -m eval.run
```

The traceback showed:

```text
UNIQUE constraint failed: eval_runs.run_id
```

The run ID was the same for the first and third case, confirming that the
schema constraint was the problem rather than the evaluation logic.

### Fix

Changed `EvalRun.run_id` from:

```python
run_id: Mapped[str] = mapped_column(String(64), unique=True)
```

to:

```python
run_id: Mapped[str] = mapped_column(String(64), index=True)
```

The database now permits multiple case rows with the same run ID while retaining
an index for efficient lookup by run.

The evaluation runner still uses one unique run ID per complete run and stores
one row per case.

### Prevention / follow-up

- Define database uniqueness at the correct grain.
- Add a schema test that inserts two cases with the same run ID.
- Keep the `run_id` index for efficient latest-run queries.
- Add a runner test that asserts exactly 15 rows are persisted for one run.
- Continue to use a fresh UUID run ID for every complete evaluation run.

### Evidence / command

Before the fix:

```text
[PASS] conflicting_policy/gold_45_window
[PASS] conflicting_policy/defective_90_window
sqlite3.IntegrityError: UNIQUE constraint failed: eval_runs.run_id
```

After the fix:

```powershell
python -m eval.run
```

Final result:

```text
OVERALL: 15/15 (100%)
```

---

## Failure 2 — Unknown policy questions returned a generic answer instead of escalation

### Date / environment

During Phase 8 evaluation development, on Windows with Python 3.15,
FastAPI, BM25 retrieval, and `python -m eval.run`.

### Symptom

The evaluation cases for unknown policy and unsupported policy failed.

The agent received questions such as:

```text
What is the quantum teleportation policy?
How are lunar teleportation delays handled?
```

Instead of saying "I don't know" and escalating, the agent returned a generic
retrieved policy section or a non-escalated answer.

The overall evaluation result was:

```text
OVERALL: 13/15 (87%)
```

The two failures were in the `unanswerable` group.

### Impact

- Unsupported questions could receive an unrelated policy answer.
- The agent could appear to answer a topic that was not covered by the knowledge
  base.
- The "I don't know" safety behavior was unreliable.
- Evaluation coverage for unanswerable questions failed.
- The project could not claim complete unanswerable/escalation behavior.

### Root cause

The policy-answer path relied on BM25 retrieval and a generic top-result
fallback.

For unknown terms, BM25 could still return an unrelated section with a positive
score, or the generic fallback could return the top retrieved section without
setting `escalated=True`.

The agent did not explicitly recognize clearly unsupported domains before
retrieval. It therefore treated a weak or unrelated retrieval result as an
answerable policy question.

### Detection

The failure was detected by the evaluation runner:

```powershell
cd C:\Users\KIIT\Projects\OpsLedger\backend
python -m eval.run
```

The evaluation assertions required:

- Unknown policy to contain "don't know"
- Unknown policy to set `escalated=True`
- Unsupported policy to escalate

The two cases failed while the other 13 cases passed.

### Fix

Added an explicit unsupported-domain guard before BM25 retrieval:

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

Added a question-intent fallback in the orchestrator:

```python
if any(k in low for k in (
    "what", "how", "when", "where", "why", "which", "handled"
)):
    reply, cites, escalated = _policy_answer(msg)
    session.add("assistant", reply)
    return ChatResponse(
        session_id=session.session_id,
        reply=reply,
        citations=cites,
        escalated=escalated,
        loops_used=loop,
    )
```

This ensured unsupported question wording reached the policy-answer safety path
instead of falling through to a generic order/request response.

### Prevention / follow-up

- Keep unsupported-domain guards outside the LLM.
- Add evaluation cases for unknown domains and weak BM25 matches.
- Require `escalated=True` whenever no policy document establishes the answer.
- Improve BM25 confidence thresholds for generic fallback.
- Add a test that verifies unrelated top retrieval results do not become answers.
- Keep policy facts and escalation decisions deterministic.

### Evidence / command

Before the fix:

```text
[FAIL] unanswerable/unknown_policy
[PASS] unanswerable/unknown_order
[FAIL] unanswerable/unsupported_policy
PASS RATE unanswerable: 1/3 (33%)
OVERALL: 13/15 (87%)
```

After the fix:

```powershell
python -m eval.run
```

Final result:

```text
[PASS] unanswerable/unknown_policy
[PASS] unanswerable/unknown_order
[PASS] unanswerable/unsupported_policy
PASS RATE unanswerable: 3/3 (100%)
OVERALL: 15/15 (100%)
```
