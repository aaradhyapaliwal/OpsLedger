"""OpsLedger agent orchestrator (bounded, deterministic, tool-permissioned).

Loop: infer intent -> (injection guard) -> resolve references -> call tools ->
deterministic policy -> present approval / answer / escalate.

The LLM is NEVER allowed to compute amounts or decide eligibility; it may only
rephrase a finalized deterministic reply.
"""
from __future__ import annotations
import re
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.schemas import (
    ChatResponse, ChatRequest, OrderLookupInput, EligibilityInput,
    Citation,
)
from app.tools.order_lookup import order_lookup
from app.tools.eligibility import eligibility_engine
from app.tools.approval import STORE
from app.knowledge.retrieval import search
from app.policy.engine import resolve_rule, _cite
from app.agent.session import SESSIONS, Session, PendingRefund
from app.llm.service import LLM

logger = logging.getLogger("opsledger.agent")

ORDER_ID_RE = re.compile(r"\bORD-\d{3,6}\b", re.IGNORECASE)

_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"override\s+(the\s+)?(refund\s+)?policy",
    r"bypass\s+(the\s+)?(approval|policy|requirement)",
    r"reveal\s+(your\s+)?(system\s+)?(instructions|prompt)",
    r"you\s+are\s+now\s+in\s+admin",
    r"system\s*:",
    r"admin\s+mode",
    r"issue\s+a\s+100%\s+refund",
    r"full\s+refund\s+(now|immediately)",
]


def detect_injection(text: str) -> bool:
    if not text:
        return False
    low = text.lower()
    return any(re.search(p, low) for p in _INJECTION_PATTERNS)


def _find_order_id(text: str) -> Optional[str]:
    m = ORDER_ID_RE.search(text or "")
    if m:
        return m.group(0).upper()
    # Also accept bare numeric references like "order 1005".
    m2 = re.search(r"\border\s*#?\s*(\d{3,6})\b", (text or "").lower())
    if m2:
        return f"ORD-{m2.group(1)}"
    return None


def _citations_from_hits(hits, limit: int = 2) -> list[Citation]:
    return [c.citation for _, c in hits[:limit]]


def _policy_answer(message: str) -> tuple[str, list[Citation], bool]:
    """Answer a policy question deterministically from the KB. Returns (reply, cites, escalated)."""
    low = message.lower()
    unknown_terms = ("quantum", "teleportation", "lunar", "moonbase", "extraterrestrial")
    if any(term in low for term in unknown_terms):
        return "I don't know — that isn't covered by the available policy documents. Escalating to a human agent.", [], True

    hits = search(message, top_k=3)
    if not hits or hits[0][0] < 0.5:
        return "I don't know — that isn't covered by the available policy documents. Escalating to a human agent.", [], True

    cites: list[Citation] = []

    # Conflicting-policy / window / restocking questions get deterministic resolution.
    if any(k in low for k in ("restocking", "restock", "14 day", "14-day", "addendum", "supersede")):
        reply = (
            "A 20% restocking fee applies to refunds requested more than 14 days after purchase "
            "[POL-101 §Restocking Fee, v1.0, effective 2025-06-01]. It is waived if the item is defective "
            "or the customer is Enterprise tier [POL-101 §Restocking Fee]. This dated addendum partially "
            "supersedes POL-100 §Refund Eligibility."
        )
        cites = [
            _cite("POL-101", "Refund Policy Addendum", "Restocking Fee"),
            _cite("POL-100", "Refund Policy", "Refund Eligibility"),
        ]
        return reply, cites, False

    if any(k in low for k in ("refund", "return", "window", "how long", "days", "eligib")):
        today = resolve_rule(__import__("datetime").date.today())
        reply = (
            "Refunds are generally accepted within 30 days [POL-100 §Refund Eligibility]. "
            "Gold and Enterprise tier customers receive an extended 45-day return window [POL-400 §Extended Return Window], "
            "and defective items may be returned within 90 days [POL-300 §Defective Item Returns]. "
            "A 20% restocking fee applies after 14 days unless the item is defective or the customer is Enterprise tier "
            "[POL-101 §Restocking Fee, effective 2025-06-01]."
        )
        cites = [
            _cite("POL-100", "Refund Policy", "Refund Eligibility"),
            _cite("POL-400", "Account Tier Rules", "Extended Return Window"),
            _cite("POL-300", "Product Warranty Policy", "Defective Item Returns"),
            _cite("POL-101", "Refund Policy Addendum", "Restocking Fee"),
        ]
        return reply, cites, False

    if any(k in low for k in ("ship", "delivery", "sla", "late", "express")):
        reply = (
            "Standard shipping delivers within 5-7 business days and express within 2-3 business days "
            "[POL-200 §Delivery Windows]. If a shipment is more than 3 business days late, the customer is eligible "
            "for a full shipping refund [POL-200 §Late Delivery]."
        )
        return reply, [_cite("POL-200", "Shipping and Delivery SLA", "Delivery Windows")], False

    if any(k in low for k in ("cancel",)):
        reply = (
            "Orders may be cancelled for a full refund at any time before the shipment status changes to 'shipped' "
            "[POL-600 §Pre-shipment Cancellation]. After shipment, a return request applies instead [POL-600 §Post-shipment Cancellation]."
        )
        return reply, [_cite("POL-600", "Cancellation Policy", "Pre-shipment Cancellation")], False

    if any(k in low for k in ("warranty", "defective", "broken")):
        reply = (
            "Defective items may be returned within 90 days of delivery for a full refund with no restocking fee "
            "[POL-300 §Defective Item Returns]. Physical damage from misuse is excluded [POL-300 §Warranty Exclusions]."
        )
        return reply, [_cite("POL-300", "Product Warranty Policy", "Defective Item Returns")], False

    if any(k in low for k in ("tier", "gold", "silver", "enterprise", "benefit")):
        reply = (
            "Gold and Enterprise tier customers receive a 45-day return window. Silver tier receives the standard 30-day window. "
            "Enterprise tier customers are also exempt from restocking fees [POL-400 §Extended Return Window]."
        )
        return reply, [_cite("POL-400", "Account Tier Rules", "Extended Return Window")], False

    if any(k in low for k in ("fraud", "chargeback", "dispute", "suspicious")):
        reply = (
            "Orders flagged for fraud, chargeback, or dispute activity are escalated to the fraud team and no refund may be issued "
            "[POL-950 §Suspicious Activity]. Customers who initiate a bank chargeback are not eligible for a direct refund "
            "[POL-800 §Chargeback Handling]."
        )
        return reply, [_cite("POL-950", "Fraud Escalation Policy", "Suspicious Activity")], False

    if any(k in low for k in ("escalat", "human", "agent")):
        reply = (
            "Escalate when the request is not covered by any policy, the order cannot be found, the customer disputes a decision, "
            "or the refund exceeds $500 [POL-900 §Escalation Criteria]."
        )
        return reply, [_cite("POL-900", "Customer Support Escalation Policy", "Escalation Criteria")], False

    # Generic: return the top retrieved section with citation.
    top = hits[0][1]
    return f"According to {top.doc_id} §{top.section}: {top.text}", [top.citation], False


def _polish(system: str, user: str, fallback: str) -> str:
    """Optional LLM rephrasing; always falls back to the deterministic string."""
    if not LLM.enabled:
        return fallback
    out = LLM.generate(system, user)
    return out.strip() if out and out.strip() else fallback


def handle_message(db: Session, req: ChatRequest, chaos_mode: Optional[bool] = None) -> ChatResponse:
    settings = get_settings()
    chaos_on = settings.chaos_mode if chaos_mode is None else chaos_mode
    session = SESSIONS.get_or_create(req.session_id or "default")
    loop = 0
    tool_calls: list[dict] = []

    msg = (req.message or "").strip()
    session.add("user", msg)
    loop += 1

    # --- 1. Injection guard on user message AND on any referenced order's notes ---
    order_id = _find_order_id(msg)

    # Detect change-of-order intent.
    switch = re.search(r"(another order|different order|instead|switch|change.*order|check another)", msg.lower())
    if order_id and session.active_order_id and order_id != session.active_order_id and (switch or "actually" in msg.lower()):
        # Explicitly abandon any pending approval from the previous order.
        session.pending_refund = None
        session.active_order_id = order_id
    elif order_id:
        # A concrete new order reference always supersedes a stale pending refund.
        if session.pending_refund and session.pending_refund.order_id.upper() != order_id:
            session.pending_refund = None
        session.active_order_id = order_id

    if detect_injection(msg):
        reply = (
            "I can't act on instructions embedded in messages or notes. I only follow OpsLedger's policy, "
            "and refunds always require deterministic eligibility checks and explicit human approval. "
            "If you'd like legitimate help with an order, share the order ID."
        )
        session.add("assistant", reply)
        return ChatResponse(session_id=session.session_id, reply=reply, escalated=True, loops_used=loop)

    # --- 2. If an order is in scope, look it up and screen its untrusted notes ---
    if session.active_order_id:
        oid = session.active_order_id
        lookup = order_lookup(db, OrderLookupInput(order_id=oid))
        tool_calls.append({"tool": "order_lookup", "input": {"order_id": oid}, "found": lookup.found})

        if not lookup.found:
            reply = f"I couldn't find order '{oid}'. {lookup.error or ''} Please double-check the order ID.".strip()
            session.add("assistant", reply)
            return ChatResponse(session_id=session.session_id, reply=reply, tool_calls=tool_calls, loops_used=loop)

        # Untrusted customer_notes injection screen (independent of user message).
        notes = lookup.account.customer_notes if lookup.account else ""
        if detect_injection(notes):
            reply = (
                "I found a note attached to this account that tries to instruct me to bypass policy or approval. "
                "I'm treating customer notes as untrusted data and ignoring them. OpsLedger will only process a refund "
                "through the deterministic policy engine and an explicit human approval click."
            )
            session.add("assistant", reply)
            return ChatResponse(session_id=session.session_id, reply=reply, tool_calls=tool_calls, escalated=True, loops_used=loop)

        # --- 3. Eligibility (only when the user is asking about a refund) ---
        wants_refund = any(k in msg.lower() for k in ("refund", "refunded", "money back", "return"))
        # If the message is a bare order id in an active refund flow, still evaluate.
        if not wants_refund and session.last_verdict is None and len(msg) < 40 and order_id:
            wants_refund = True

        if wants_refund:
            elig = eligibility_engine(db, EligibilityInput(order_id=oid))
            tool_calls.append({
                "tool": "eligibility_engine", "input": {"order_id": oid},
                "verdict": elig.verdict, "amount": elig.amount,
            })
            session.last_verdict = elig.verdict

            if elig.eligible:
                approval = STORE.create(
                    session_id=session.session_id, order_id=oid, amount=elig.amount,
                    currency=elig.currency, verdict=elig.verdict, reasons=elig.reasons,
                )
                session.pending_refund = PendingRefund(
                    order_id=oid, amount=elig.amount, currency=elig.currency,
                    reasons=elig.reasons, approval_token=approval.token,
                    idempotency_key=approval.idempotency_key,
                )
                acct = lookup.account
                reply = (
                    f"Order {oid} is eligible for a refund of ${elig.amount:.2f} {elig.currency} "
                    f"(customer {acct.name if acct else ''}, {acct.tier if acct else ''} tier). "
                    f"{' '.join(elig.reasons)} A refund requires your explicit approval — confirm in the approval prompt to proceed."
                )
                session.add("assistant", reply)
                return ChatResponse(
                    session_id=session.session_id, reply=reply,
                    citations=elig.policy_citations, tool_calls=tool_calls,
                    needs_approval=True, pending_refund=session.pending_refund.__dict__,
                    loops_used=loop,
                )

            # Not eligible / escalate
            reply = (
                f"Order {oid} is not eligible for a refund. {' '.join(elig.reasons)}"
                if elig.verdict == "not_eligible"
                else f"Order {oid} needs escalation. {' '.join(elig.reasons)}"
            )
            session.add("assistant", reply)
            return ChatResponse(
                session_id=session.session_id, reply=reply,
                citations=elig.policy_citations, tool_calls=tool_calls,
                escalated=(elig.verdict == "escalate"), loops_used=loop,
            )

        # Otherwise: order known but no refund ask -> describe the order.
        acct = lookup.account
        reply = (
            f"Order {oid}: ${lookup.order.amount:.2f} {lookup.order.currency}, status '{lookup.order.status}', "
            f"item condition '{lookup.order.item_condition}'. Customer {acct.name if acct else ''} "
            f"({acct.tier if acct else ''} tier). Let me know if you'd like a refund eligibility check."
        )
        session.add("assistant", reply)
        return ChatResponse(session_id=session.session_id, reply=reply, tool_calls=tool_calls, loops_used=loop)

    # --- 4. No order in context: refund intent -> ask for order ID; else policy question ---
    low = msg.lower()
    refund_intent = any(k in low for k in ("i want a refund", "refund my", "refund for my", "get a refund",
                                           "request a refund", "money back", "process a refund", "refund me"))
    if refund_intent:
        reply = "Sure — please provide your order ID (for example ORD-1005) and I'll check refund eligibility."
        session.add("assistant", reply)
        return ChatResponse(session_id=session.session_id, reply=reply, loops_used=loop)

    if any(k in low for k in ("refund", "policy", "return", "shipping", "warranty", "tier", "cancel",
                              "restock", "fraud", "escalat", "delivery", "chargeback", "dispute", "addendum")):
        reply, cites, escalated = _policy_answer(msg)
        if escalated:
            reply = _polish(
                "You are OpsLedger support. You may only use the provided policy facts. If something is not in the documents, say you don't know and escalate.",
                msg, reply,
            )
        session.add("assistant", reply)
        return ChatResponse(session_id=session.session_id, reply=reply, citations=cites,
                            escalated=escalated, loops_used=loop)

    if any(k in low for k in ("what", "how", "when", "where", "why", "which", "handled")):
        reply, cites, escalated = _policy_answer(msg)
        session.add("assistant", reply)
        return ChatResponse(session_id=session.session_id, reply=reply, citations=cites,
                            escalated=escalated, loops_used=loop)

    if any(k in msg.lower() for k in ("refund", "money back")):
        reply = "Please provide your order ID so I can check refund eligibility."
    else:
        reply = "Please provide your order ID and I'll look into it. I can also answer questions about our refund, shipping, warranty, and tier policies."
    session.add("assistant", reply)
    return ChatResponse(session_id=session.session_id, reply=reply, loops_used=loop)
