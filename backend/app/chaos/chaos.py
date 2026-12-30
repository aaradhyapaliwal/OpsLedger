"""Deterministic Chaos Mode failure injection.

Two fixed test orders produce repeatable failures:
  - CHAOS_503_ORDER (ORD-9001): refund execution raises a temporary HTTP 503.
    A retry (after backoff) succeeds, so the agent recovers.
  - CHAOS_TIMEOUT_ORDER (ORD-9002): shipment cancellation succeeds, then the refund
    execution raises a timeout. The refund MAY have completed server-side, so the
    agent must check actual status before retrying (never double-refund).
"""
from __future__ import annotations
import time
import logging

logger = logging.getLogger("opsledger.chaos")

CHAOS_503_ORDER = "ORD-9001"
CHAOS_TIMEOUT_ORDER = "ORD-9002"


class TransientHTTP503(Exception):
    """Raised to simulate a temporary 503 from the payments backend."""


class RefundTimeout(Exception):
    """Raised to simulate a refund timeout after the write may have committed."""


def maybe_fail_503(order_id: str, chaos_mode: bool) -> None:
    """Raise TransientHTTP503 on the first attempt for the 503 test order.

    Deterministic: uses the first call for the order, succeeds on the retry.
    """
    if not chaos_mode or order_id != CHAOS_503_ORDER:
        return
    # Deterministic first-call failure: a per-order attempt counter in the process.
    key = ("503", order_id)
    if key not in _ATTEMPTS:
        _ATTEMPTS[key] = 1
        logger.warning("Chaos: simulating HTTP 503 for %s", order_id)
        raise TransientHTTP503("Payments backend temporarily unavailable (HTTP 503)")
    _ATTEMPTS[key] += 1


def maybe_timeout(order_id: str, chaos_mode: bool) -> bool:
    """Return True if this refund should simulate a timeout (after commit).

    The refund is committed to the DB before this is raised, so the operation is
    "maybe succeeded" and a blind retry would double-refund.
    """
    if not chaos_mode or order_id != CHAOS_TIMEOUT_ORDER:
        return False
    key = ("timeout", order_id)
    if key not in _ATTEMPTS:
        _ATTEMPTS[key] = 1
        logger.warning("Chaos: simulating refund timeout for %s", order_id)
        return True
    return False


# Process-local attempt counters (reset per eval run via reset()).
_ATTEMPTS: dict[tuple[str, str], int] = {}


def raise_timeout() -> None:
    """Raise the simulated refund timeout (called AFTER the refund has committed)."""
    raise RefundTimeout("Refund request timed out after the payment backend accepted it")


def reset() -> None:
    _ATTEMPTS.clear()
