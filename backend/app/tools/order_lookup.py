"""Tool 1 — Order Lookup.

Strictly typed input (OrderLookupInput) -> structured OrderLookupResult.
Retrieves order + account + shipment + refund history, handling missing/invalid
IDs safely (never raises for a bad ID; returns found=False with an error message).
"""
from __future__ import annotations
from sqlalchemy.orm import Session

from app.models import Account, Order, Refund, Shipment
from app.schemas import (
    OrderLookupInput, OrderLookupResult, OrderOut, AccountOut, ShipmentOut, RefundOut,
)


def order_lookup(db: Session, payload: OrderLookupInput) -> OrderLookupResult:
    oid = payload.order_id.strip().upper()
    if not oid:
        return OrderLookupResult(found=False, error="Order ID is empty.")

    order = db.query(Order).filter(Order.order_id == oid).first()
    if not order:
        return OrderLookupResult(found=False, error=f"No order found with ID '{oid}'.")

    account = db.query(Account).filter(Account.id == order.account_id).first()
    shipment = db.query(Shipment).filter(Shipment.order_id == order.id).first()
    refunds = db.query(Refund).filter(Refund.order_id == order.id).order_by(Refund.id).all()

    return OrderLookupResult(
        found=True,
        order=OrderOut.model_validate(order),
        account=AccountOut.model_validate(account) if account else None,
        shipment=ShipmentOut.model_validate(shipment) if shipment else None,
        refunds=[RefundOut.model_validate(r) for r in refunds],
    )
