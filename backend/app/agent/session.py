"""In-memory multi-turn session state for the OpsLedger agent."""
from __future__ import annotations
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class PendingRefund:
    order_id: str
    amount: float
    currency: str
    reasons: list[str]
    approval_token: str
    idempotency_key: str


@dataclass
class Session:
    session_id: str
    messages: list[dict] = field(default_factory=list)
    active_order_id: Optional[str] = None
    pending_refund: Optional[PendingRefund] = None
    last_verdict: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def add(self, role: str, content: str, **extra) -> None:
        self.messages.append({"role": role, "content": content, "ts": datetime.now(timezone.utc).isoformat(), **extra})


class SessionStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, Session] = {}

    def get_or_create(self, session_id: str) -> Session:
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = Session(session_id=session_id)
            return self._sessions[session_id]

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()


SESSIONS = SessionStore()
