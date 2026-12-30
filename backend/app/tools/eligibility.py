"""Tool 2 — Eligibility Engine.

Wraps the deterministic policy engine. Input: order_id. Output: EligibilityResult
(verdict, eligible, amount, reasons, citations). No LLM maths involved.
"""
from __future__ import annotations
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models import Account, Order, Refund, Shipment
from app.schemas import EligibilityInput, EligibilityResult, OrderOut, AccountOut, ShipmentOut, RefundOut
from app.policy.engine import compute_eligibility


def eligibility_engine(db: Session, payload: EligibilityInput, now: datetime | None = None) -> EligibilityResult:
    oid = payload.order_id.strip().upper()
    order = db.query(Order).filter(Order.order_id == oid).first()
    if not order:
        return EligibilityResult(
            order_id=oid, verdict="escalate", eligible=False, amount=0.0,
            reasons=[f"No order found with ID '{oid}'. Escalating to support."],
            computed_by="deterministic_policy_engine",
        )

    account = db.query(Account).filter(Account.id == order.account_id).first()
    shipment = db.query(Shipment).filter(Shipment.order_id == order.id).first()
    refunds = db.query(Refund).filter(Refund.order_id == order.id).all()

    return compute_eligibility(
        order=OrderOut.model_validate(order),
        account=AccountOut.model_validate(account),
        shipment=ShipmentOut.model_validate(shipment) if shipment else None,
        refunds=[RefundOut.model_validate(r) for r in refunds],
        now=now or datetime.now(timezone.utc),
    )
