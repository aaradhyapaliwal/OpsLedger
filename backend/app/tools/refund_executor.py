"""Tool 3 — Refund Executor.

Safety properties:
  1. Requires a valid, unused approval token (human confirmation click).
  2. Requires an idempotency key. Replays return the original result, never a new refund.
  3. Re-validates eligibility right before execution (defence in depth).
  4. Writes inside a DB transaction; the unique constraint on Refund.idempotency_key
     plus a per-order lock prevents double refunds under double-click and concurrency.
  5. Chaos Mode:
     - ORD-9001 -> transient HTTP 503 -> retried with exponential backoff, succeeds.
     - ORD-9002 -> shipment cancel succeeds, refund committed, then a timeout is
       simulated. The caller must check actual status before any retry.
"""
from __future__ import annotations
import threading
import time
import uuid
import logging
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Account, Order, Refund, Shipment
from app.schemas import (
    RefundExecuteInput, RefundExecuteResult, EligibilityInput, RefundOut,
)
from app.tools.eligibility import eligibility_engine
from app.tools.approval import STORE
from app.chaos import chaos

logger = logging.getLogger("opsledger.refund")

_ORDER_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(order_id: str) -> threading.Lock:
    with _LOCKS_GUARD:
        if order_id not in _ORDER_LOCKS:
            _ORDER_LOCKS[order_id] = threading.Lock()
        return _ORDER_LOCKS[order_id]


def _result_from_refund(refund: Refund, replay: bool, message: str) -> RefundExecuteResult:
    return RefundExecuteResult(
        order_id="", refund_id=refund.refund_id, status=refund.status,
        amount=refund.amount, currency=refund.currency,
        message=message, idempotent_replay=replay,
        already_refunded=refund.status == "completed",
    )


def refund_executor(
    db: Session, payload: RefundExecuteInput, chaos_mode: bool = False,
    max_retries: int = 3, base_backoff: float = 0.05,
) -> RefundExecuteResult:
    oid = payload.order_id.strip().upper()

    # --- 1. Human approval gate ---
    approval = STORE.get(payload.approval_token)
    if approval is None:
        return RefundExecuteResult(
            order_id=oid, status="failed", amount=0.0,
            message="Approval required: invalid, expired, or already-used approval token. No refund executed.",
        )
    if approval.order_id.upper() != oid:
        return RefundExecuteResult(
            order_id=oid, status="failed", amount=0.0,
            message="Approval token does not match this order. No refund executed.",
        )
    if approval.idempotency_key != payload.idempotency_key:
        return RefundExecuteResult(
            order_id=oid, status="failed", amount=0.0,
            message="Idempotency key does not match the approved request. No refund executed.",
        )

    order = db.query(Order).filter(Order.order_id == oid).first()
    if not order:
        return RefundExecuteResult(order_id=oid, status="failed", message="Order not found.")

    # --- 2. Idempotency: exact replay by idempotency key ---
    existing = db.query(Refund).filter(Refund.idempotency_key == payload.idempotency_key).first()
    if existing:
        return RefundExecuteResult(
            order_id=oid, refund_id=existing.refund_id, status=existing.status,
            amount=existing.amount, currency=existing.currency,
            message="Idempotent replay: this exact refund request was already processed.",
            already_refunded=True, idempotent_replay=True,
        )

    # --- 3. Per-order lock + duplicate guard (double-click / concurrent) ---
    lock = _lock_for(oid)
    with lock:
        # Re-check after acquiring the lock.
        existing = db.query(Refund).filter(Refund.idempotency_key == payload.idempotency_key).first()
        if existing:
            return RefundExecuteResult(
                order_id=oid, refund_id=existing.refund_id, status=existing.status,
                amount=existing.amount, currency=existing.currency,
                message="Idempotent replay: already processed.", already_refunded=True, idempotent_replay=True,
            )
        active = db.query(Refund).filter(
            Refund.order_id == order.id,
            Refund.status.in_(["pending", "approved", "completed"]),
        ).first()
        if active:
            return RefundExecuteResult(
                order_id=oid, refund_id=active.refund_id, status=active.status,
                amount=active.amount, currency=active.currency,
                message="Blocked: this order already has an active or completed refund. Duplicate prevented.",
                already_refunded=True,
            )

        if not approval.is_valid():
            return RefundExecuteResult(
                order_id=oid, status="failed", amount=0.0,
                message="Approval required: invalid, expired, or already-used approval token. No refund executed.",
            )
        consumed = STORE.consume(payload.approval_token)
        if consumed is None:
            existing = db.query(Refund).filter(Refund.idempotency_key == payload.idempotency_key).first()
            if existing:
                return _result_from_refund(existing, True, "Idempotent replay (concurrent).")
            return RefundExecuteResult(
                order_id=oid, status="failed", amount=0.0,
                message="Approval token could not be consumed. No refund executed.",
            )

        # --- 4. Re-validate eligibility deterministically ---
        elig = eligibility_engine(db, EligibilityInput(order_id=oid))
        if not elig.eligible:
            return RefundExecuteResult(
                order_id=oid, status="failed", amount=0.0,
                message=f"Eligibility re-check failed: {elig.verdict}. Reasons: {'; '.join(elig.reasons)}",
            )

        # --- 5. Simulate shipment cancellation for the timeout scenario ---
        shipment = db.query(Shipment).filter(Shipment.order_id == order.id).first()
        original_shipment_status = shipment.status if shipment else None
        if shipment and chaos_mode and oid == chaos.CHAOS_TIMEOUT_ORDER:
            shipment.status = "cancelled"
            db.flush()
            logger.info("Chaos: shipment %s cancelled before refund for %s", shipment.shipment_id, oid)

        # --- 6. Execute refund with retry/backoff on transient 503 ---
        result = _execute_with_retries(
            db, order, elig.amount, payload, chaos_mode, max_retries, base_backoff,
            shipment=shipment, original_shipment_status=original_shipment_status,
        )
        return result


def _execute_with_retries(
    db: Session, order: Order, amount: float, payload: RefundExecuteInput,
    chaos_mode: bool, max_retries: int, base_backoff: float,
    shipment: Shipment | None = None, original_shipment_status: str | None = None,
) -> RefundExecuteResult:
    oid = order.order_id
    last_err: str | None = None
    for attempt in range(1, max_retries + 1):
        try:
            # Deterministic transient 503 (first attempt) for the 503 test order.
            chaos.maybe_fail_503(oid, chaos_mode)

            refund = Refund(
                refund_id=f"REF-{uuid.uuid4().hex[:10].upper()}",
                order_id=order.id,
                amount=amount,
                currency=order.currency,
                status="completed",
                reason=payload.reason or "Approved refund",
                idempotency_key=payload.idempotency_key,
                completed_at=datetime.now(timezone.utc),
            )
            db.add(refund)
            try:
                db.commit()
            except IntegrityError:
                # Concurrent duplicate with same idempotency key -> replay.
                db.rollback()
                existing = db.query(Refund).filter(Refund.idempotency_key == payload.idempotency_key).first()
                if existing:
                    return _result_from_refund(existing, True, "Idempotent replay (concurrent).")
                raise

            # Chaos timeout AFTER commit: the refund IS persisted, the response is lost.
            if chaos.maybe_timeout(oid, chaos_mode):
                chaos.raise_timeout()

            return RefundExecuteResult(
                order_id=oid, refund_id=refund.refund_id, status="completed",
                amount=amount, currency=order.currency,
                message=f"Refund of {amount:.2f} {order.currency} completed for {oid}.",
            )

        except chaos.TransientHTTP503 as e:
            db.rollback()
            last_err = str(e)
            backoff = base_backoff * (2 ** (attempt - 1))
            logger.warning("Transient 503 attempt %d/%d for %s; retrying in %.2fs", attempt, max_retries, oid, backoff)
            time.sleep(backoff)
            continue
        except chaos.RefundTimeout:
            # Do NOT blindly retry: check the actual refund status first.
            db.rollback()
            existing = _find_refund_by_key(db, payload.idempotency_key, oid)
            if existing:
                return RefundExecuteResult(
                    order_id=oid, refund_id=existing.refund_id, status=existing.status,
                    amount=existing.amount, currency=existing.currency,
                    message="Refund timed out but was verified as completed. No second refund issued.",
                    already_refunded=True,
                )
            last_err = "Refund timed out and status could not be confirmed."
            continue

    compensation_restored = False
    compensation_error: str | None = None
    if shipment and original_shipment_status and oid == chaos.CHAOS_TIMEOUT_ORDER:
        try:
            db.rollback()
            db.expire_all()
            current = db.query(Shipment).filter(Shipment.id == shipment.id).first()
            if current:
                current.status = original_shipment_status
                db.commit()
                compensation_restored = True
        except SQLAlchemyError as e:
            db.rollback()
            compensation_error = str(e)
            logger.exception("Shipment compensation failed for %s", oid)

    message = f"Refund failed after {max_retries} attempts: {last_err}. Escalated to support."
    if compensation_restored:
        message += " Shipment cancellation was compensated and restored."
    elif compensation_error:
        message += f" Shipment compensation failed ({compensation_error}); manual intervention required."
    return RefundExecuteResult(
        order_id=oid, status="failed", amount=0.0,
        message=message, needs_compensation=not compensation_restored,
    )


def _find_refund_by_key(db: Session, idempotency_key: str, order_id: str) -> Refund | None:
    db.expire_all()
    return db.query(Refund).filter(Refund.idempotency_key == idempotency_key).first()
