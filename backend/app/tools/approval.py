"""Human-approval store.

An ApprovalRequest is created with an unguessable token bound to:
  - session_id, order_id, amount, eligibility verdict, idempotency_key.

A refund can only execute when a matching, unused, unexpired approval token is
presented. This guarantees no refund happens merely because the LLM "decided" to.
"""
from __future__ import annotations
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class PendingApproval:
    token: str
    session_id: str
    order_id: str
    amount: float
    currency: str
    verdict: str
    reasons: list[str]
    idempotency_key: str
    created_at: datetime = field(default_factory=_now)
    used: bool = False
    expires_at: datetime = field(default_factory=lambda: _now() + timedelta(minutes=30))

    def is_valid(self) -> bool:
        return not self.used and _now() < self.expires_at


class ApprovalStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: dict[str, PendingApproval] = {}

    def create(self, session_id: str, order_id: str, amount: float, currency: str,
               verdict: str, reasons: list[str]) -> PendingApproval:
        pa = PendingApproval(
            token=uuid.uuid4().hex, session_id=session_id, order_id=order_id,
            amount=amount, currency=currency, verdict=verdict,
            reasons=list(reasons), idempotency_key=uuid.uuid4().hex,
        )
        with self._lock:
            self._items[pa.token] = pa
        return pa

    def get(self, token: str) -> PendingApproval | None:
        with self._lock:
            return self._items.get(token)

    def consume(self, token: str) -> PendingApproval | None:
        with self._lock:
            pa = self._items.get(token)
            if pa and pa.is_valid():
                pa.used = True
                return pa
            return None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


STORE = ApprovalStore()
