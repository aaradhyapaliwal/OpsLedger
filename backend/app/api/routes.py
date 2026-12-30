"""FastAPI application and routes for OpsLedger."""
from __future__ import annotations
import uuid
import logging
import sqlite3
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.seed import init_db, CHAOS_503_ORDER, CHAOS_TIMEOUT_ORDER
from app.models import Account, Order, Shipment, Refund, EvalRun
from app.schemas import (
    ChatRequest, ChatResponse, OrderLookupInput, OrderLookupResult,
    RefundExecuteInput, RefundExecuteResult, ChaosStatus, ApprovalPreview,
    ApprovalRequest,
)
from app.agent.orchestrator import handle_message
from app.agent.session import SESSIONS
from app.tools.order_lookup import order_lookup
from app.tools.eligibility import eligibility_engine
from app.tools.refund_executor import refund_executor
from app.tools.approval import STORE
from app.chaos import chaos
from app.knowledge.docs import DOCS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("opsledger.api")

settings = get_settings()
app = FastAPI(title="OpsLedger API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()
    logger.info("OpsLedger API started; DB ready.")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "chaos_default": settings.chaos_mode, "llm_provider": settings.llm_provider}


@app.get("/api/chaos", response_model=ChaosStatus)
def chaos_status() -> ChaosStatus:
    return ChaosStatus(
        chaos_mode=settings.chaos_mode,
        test_order_503=CHAOS_503_ORDER,
        test_order_refund_timeout=CHAOS_TIMEOUT_ORDER,
    )


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    if not req.session_id:
        req.session_id = uuid.uuid4().hex
    return handle_message(db, req, chaos_mode=req.chaos_mode)


@app.get("/api/orders")
def list_orders(db: Session = Depends(get_db)) -> list[dict]:
    """Read-only orders + refunds table for the dashboard."""
    orders = db.query(Order).order_by(Order.order_id).all()
    rows: list[dict] = []
    for o in orders:
        acct = db.query(Account).filter(Account.id == o.account_id).first()
        ship = db.query(Shipment).filter(Shipment.order_id == o.id).first()
        refunds = db.query(Refund).filter(Refund.order_id == o.id).all()
        latest = refunds[-1] if refunds else None
        rows.append({
            "order_id": o.order_id,
            "customer": acct.name if acct else "",
            "tier": acct.tier if acct else "",
            "amount": o.amount,
            "currency": o.currency,
            "status": o.status,
            "item_condition": o.item_condition,
            "shipment_status": ship.status if ship else "",
            "refund_status": latest.status if latest else "none",
            "refund_amount": latest.amount if latest else 0.0,
            "created_at": o.created_at.isoformat() if o.created_at else "",
        })
    return rows


@app.get("/api/knowledge")
def list_knowledge() -> list[dict]:
    """Read-only operational policy documents."""
    return DOCS


@app.get("/api/evaluations")
def list_evaluations(db: Session = Depends(get_db)) -> dict:
    """Latest evaluation run with per-case results."""
    try:
        conn = sqlite3.connect("eval_opsledger.db")
        conn.row_factory = sqlite3.Row
        latest = conn.execute(
            "SELECT run_id, ran_at FROM eval_runs ORDER BY ran_at DESC LIMIT 1"
        ).fetchone()
        if not latest:
            conn.close()
            return {"run_id": "", "cases": []}
        rows = conn.execute(
            "SELECT \"group\", case_name, passed, detail, ran_at FROM eval_runs "
            "WHERE run_id = ? ORDER BY \"group\", case_name",
            (latest["run_id"],),
        ).fetchall()
        conn.close()
    except sqlite3.Error:
        return {"run_id": "", "cases": []}
    return {
        "run_id": latest["run_id"],
        "ran_at": latest["ran_at"],
        "cases": [
            {
                "group": r["group"],
                "case_name": r["case_name"],
                "passed": bool(r["passed"]),
                "detail": r["detail"],
                "ran_at": r["ran_at"],
            }
            for r in rows
        ],
    }


@app.post("/api/tools/order-lookup", response_model=OrderLookupResult)
def tool_order_lookup(payload: OrderLookupInput, db: Session = Depends(get_db)) -> OrderLookupResult:
    return order_lookup(db, payload)


@app.post("/api/tools/eligibility")
def tool_eligibility(payload: OrderLookupInput, db: Session = Depends(get_db)):
    return eligibility_engine(db, payload)


@app.post("/api/tools/refund/execute", response_model=RefundExecuteResult)
def tool_refund_execute(payload: RefundExecuteInput, db: Session = Depends(get_db)) -> RefundExecuteResult:
    return refund_executor(db, payload, chaos_mode=settings.chaos_mode)


@app.get("/api/approval/{token}")
def approval_preview(token: str, db: Session = Depends(get_db)) -> ApprovalPreview:
    pa = STORE.get(token)
    if pa is None:
        raise HTTPException(status_code=404, detail="Approval request not found or expired.")
    lookup = order_lookup(db, OrderLookupInput(order_id=pa.order_id))
    customer = lookup.account.name if lookup.account else ""
    return ApprovalPreview(
        session_id=pa.session_id, order_id=pa.order_id, customer_name=customer,
        amount=pa.amount, currency=pa.currency, eligibility_status=pa.verdict,
        reasons=pa.reasons, approval_token=pa.token, idempotency_key=pa.idempotency_key,
    )


@app.post("/api/approval/approve", response_model=RefundExecuteResult)
def approval_approve(
    payload: ApprovalRequest,
    db: Session = Depends(get_db),
) -> RefundExecuteResult:
    pa = STORE.get(payload.approval_token)
    if pa is None:
        raise HTTPException(status_code=404, detail="Approval request not found or expired.")
    if pa.session_id != payload.session_id:
        raise HTTPException(status_code=403, detail="Approval token does not belong to this session.")
    if pa.idempotency_key != payload.idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency key does not match the approval.")
    return refund_executor(
        db,
        RefundExecuteInput(
            order_id=pa.order_id,
            approval_token=payload.approval_token,
            idempotency_key=payload.idempotency_key,
            reason="Approved via OpsLedger approval modal",
        ),
        chaos_mode=settings.chaos_mode,
    )


@app.post("/api/chaos/reset")
def chaos_reset() -> dict:
    chaos.reset()
    STORE.clear()
    SESSIONS.clear()
    return {"reset": True}
