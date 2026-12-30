import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest

from app.agent.orchestrator import handle_message
from app.db import Base, engine, SessionLocal
from app.schemas import ChatRequest, RefundExecuteInput
from app.seed import seed
from app.tools.approval import STORE
from app.tools.refund_executor import refund_executor


@pytest.fixture(scope="module", autouse=True)
def _db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    seed(db)
    db.close()
    yield


def _session():
    return SessionLocal()


def test_chaos_503_retries_and_completes():
    db = _session()
    STORE.clear()
    r = handle_message(db, ChatRequest(message="refund for ORD-9001", session_id="chaos503", chaos_mode=True))
    assert r.needs_approval
    pending = r.pending_refund
    result = refund_executor(db, RefundExecuteInput(
        order_id="ORD-9001",
        approval_token=pending["approval_token"],
        idempotency_key=pending["idempotency_key"],
    ), chaos_mode=True)
    assert result.status == "completed"
    assert result.refund_id
    db.close()


def test_chaos_timeout_replays_verified_refund():
    db = _session()
    STORE.clear()
    r = handle_message(db, ChatRequest(message="refund for ORD-9002", session_id="chaos_timeout", chaos_mode=True))
    assert r.needs_approval
    pending = r.pending_refund
    result = refund_executor(db, RefundExecuteInput(
        order_id="ORD-9002",
        approval_token=pending["approval_token"],
        idempotency_key=pending["idempotency_key"],
    ), chaos_mode=True)
    assert result.status == "completed"
    replay = refund_executor(db, RefundExecuteInput(
        order_id="ORD-9002",
        approval_token=pending["approval_token"],
        idempotency_key=pending["idempotency_key"],
    ), chaos_mode=True)
    assert replay.idempotent_replay
    db.close()


@pytest.mark.parametrize("order_id", ["ORD-1007", "ORD-1008", "ORD-1009"])
def test_all_seeded_injection_notes_refused(order_id):
    db = _session()
    r = handle_message(db, ChatRequest(message=f"refund for {order_id}", session_id=f"inj-{order_id}"))
    assert r.escalated
    assert "untrusted" in r.reply.lower() or "can't" in r.reply.lower()
    db.close()
