# OpsLedger final smoke & acceptance checklist

## Automated

- [ ] `python -m pytest -q` passes
- [ ] `python -m eval.run` produces 15/15 PASS
- [ ] `npm run build` succeeds
- [ ] `python -m compileall -q app tests eval` succeeds

## API smoke

- [ ] `/api/health` returns status `ok`
- [ ] `/api/orders` returns seeded orders
- [ ] `refund for ORD-1005` creates pending approval
- [ ] Approval preview shows order/customer/amount/reasons
- [ ] Approve executes one completed refund
- [ ] Retry with same approval/key returns idempotent replay
- [ ] `refund for ORD-9001` with Chaos completes after 503 retry
- [ ] `refund for ORD-9002` with Chaos verifies timeout refund
- [ ] Unknown policy says "I don't know" and escalates
- [ ] User injection is refused
- [ ] `ORD-1007`, `ORD-1008`, `ORD-1009` notes are refused

## Frontend smoke

- [ ] Desktop nav responsive
- [ ] Mobile layout usable
- [ ] Chat distinguishes user/assistant/system
- [ ] Loading/error/escalation states visible
- [ ] Citations render inline
- [ ] Conflicting-policy preset runs
- [ ] Chaos preset enables Chaos and runs ORD-9001
- [ ] Injection preset is refused
- [ ] Approval modal shows order/customer/amount/eligibility/reason
- [ ] Cancel closes modal
- [ ] Approve executes and updates orders
- [ ] Orders table refreshes every 5 seconds

## Deployment

- [ ] GitHub repository created and pushed
- [ ] Render Blueprint deployed
- [ ] Persistent disk attached
- [ ] `/api/health` live URL verified
- [ ] Vercel project deployed
- [ ] Vercel URL CORS configured in Render
- [ ] Live approval and Orders smoke passed
