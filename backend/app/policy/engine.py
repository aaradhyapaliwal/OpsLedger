"""Deterministic policy engine.

ALL refund maths, eligibility decisions, and policy precedence live HERE in backend
code. The LLM never computes amounts or decides which policy wins.

Design:
- Policies are expressed as declarative rules in a registry keyed by doc_id + section.
- Effective-date resolution: among all rules that could apply, we select the one with
  the latest effective_date that is <= "today" (the evaluation date), then break ties
  by the highest `precedence`. A dated addendum carries `supersedes` to partially
  replace an older rule; the engine applies the addendum's override fields.
- Conflicting rules: when two rules with the SAME effective date genuinely conflict on
  the same dimension, `precedence` decides deterministically (higher wins).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Optional
from app.schemas import Citation, EligibilityResult, OrderOut, AccountOut, ShipmentOut


# ---------------------------------------------------------------------------
# Rule primitives
# ---------------------------------------------------------------------------
@dataclass
class PolicyRule:
    doc_id: str
    title: str
    section: str
    version: str
    effective_date: date
    precedence: int = 0
    supersedes: str = ""  # doc_id this rule partly replaces
    # Deterministic parameters (the "maths" the LLM is forbidden from doing):
    refund_pct: float = 0.0
    restocking_fee_pct: float = 0.0
    min_days: int = 0
    max_days: int = 365 * 10
    tier_min: str = "Standard"  # minimum tier eligible
    conditions: dict = field(default_factory=dict)

    @property
    def citation(self) -> Citation:
        return Citation(
            doc_id=self.doc_id,
            title=self.title,
            section=self.section,
            version=self.version,
            effective_date=datetime.combine(self.effective_date, datetime.min.time(), tzinfo=timezone.utc),
        )


# Registry of candidate rules. Effective-date + precedence resolution happens in
# resolve_rule() below — this is the ONLY place policy "wins" is decided.
RULES: list[PolicyRule] = [
    # --- Refund Policy (POL-100) — the base refund rule ---
    PolicyRule(
        doc_id="POL-100", title="Refund Policy", section="Refund Eligibility",
        version="1.3", effective_date=date(2025, 1, 1), precedence=10,
        refund_pct=1.0, restocking_fee_pct=0.0,
        min_days=0, max_days=30, tier_min="Standard",
        conditions={"item_ok": ["new", "used", "defective"]},
    ),
    # --- Addendum A-101 (dated) PARTIALLY SUPERSEDES POL-100 §Refund Eligibility ---
    # Restocking fee applies after 14 days UNLESS item is defective OR tier >= Enterprise.
    PolicyRule(
        doc_id="POL-101", title="Refund Policy Addendum", section="Restocking Fee",
        version="1.0", effective_date=date(2025, 6, 1), precedence=20,
        supersedes="POL-100",
        refund_pct=1.0, restocking_fee_pct=0.20,
        min_days=14, max_days=30, tier_min="Standard",
        conditions={"waive_if_defective": True, "waive_if_enterprise": True},
    ),
    # --- Conflicting rule A: 30-day window (Warranty Policy POL-300) ---
    PolicyRule(
        doc_id="POL-300", title="Product Warranty Policy", section="Defective Item Returns",
        version="2.0", effective_date=date(2025, 3, 1), precedence=30,
        refund_pct=1.0, restocking_fee_pct=0.0,
        min_days=0, max_days=90, tier_min="Standard",
        conditions={"item_ok": ["defective"]},
    ),
    # --- Conflicting rule B: Account Tier Rules (POL-400) — Gold/Enterprise get 45 days ---
    PolicyRule(
        doc_id="POL-400", title="Account Tier Rules", section="Extended Return Window",
        version="1.1", effective_date=date(2025, 2, 15), precedence=25,
        refund_pct=1.0, restocking_fee_pct=0.0,
        min_days=0, max_days=45, tier_min="Gold",
        conditions={"tier_window": True},
    ),
    # --- Regional Exceptions (POL-500) — EU/UK 14-day statutory, non-refundable shipping ---
    PolicyRule(
        doc_id="POL-500", title="Regional Exceptions", section="EU UK Consumer Rights",
        version="1.2", effective_date=date(2025, 4, 10), precedence=35,
        refund_pct=1.0, restocking_fee_pct=0.0,
        min_days=0, max_days=14, tier_min="Standard",
        conditions={"region": ["EU", "UK"], "statutory": True},
    ),
    # --- Shipping & Delivery SLA (POL-200) — late delivery refund trigger ---
    PolicyRule(
        doc_id="POL-200", title="Shipping and Delivery SLA", section="Late Delivery",
        version="1.4", effective_date=date(2025, 1, 15), precedence=15,
        refund_pct=0.0, restocking_fee_pct=0.0,
        conditions={"late_delivery": True},
    ),
    # --- Cancellation Policy (POL-600) ---
    PolicyRule(
        doc_id="POL-600", title="Cancellation Policy", section="Pre-shipment Cancellation",
        version="1.0", effective_date=date(2025, 1, 5), precedence=12,
        refund_pct=1.0, restocking_fee_pct=0.0,
        conditions={"cancelled_before_shipment": True},
    ),
    # --- Return and Restocking Policy (POL-700) ---
    PolicyRule(
        doc_id="POL-700", title="Return and Restocking Policy", section="Restocking Rules",
        version="2.1", effective_date=date(2025, 5, 20), precedence=18,
        refund_pct=0.9, restocking_fee_pct=0.15,
        conditions={"open_box": True},
    ),
    # --- Payment Dispute Policy (POL-800) ---
    PolicyRule(
        doc_id="POL-800", title="Payment Dispute Policy", section="Chargeback Handling",
        version="1.0", effective_date=date(2025, 2, 1), precedence=14,
        refund_pct=1.0, restocking_fee_pct=0.0,
        conditions={"chargeback": True},
    ),
    # --- Customer Support Escalation Policy (POL-900) ---
    PolicyRule(
        doc_id="POL-900", title="Customer Support Escalation Policy", section="Escalation Criteria",
        version="1.1", effective_date=date(2025, 3, 20), precedence=40,
        refund_pct=0.0, restocking_fee_pct=0.0,
        conditions={"requires_manual_review": True},
    ),
    # --- Fraud Escalation Policy (POL-950) ---
    PolicyRule(
        doc_id="POL-950", title="Fraud Escalation Policy", section="Suspicious Activity",
        version="1.0", effective_date=date(2025, 4, 1), precedence=50,
        refund_pct=0.0, restocking_fee_pct=0.0,
        conditions={"fraud_flag": True},
    ),
]


def resolve_rule(
    effective: date,
    *,
    doc_id: str | None = None,
    section: str | None = None,
) -> PolicyRule | None:
    """Deterministic effective-date + precedence resolution.

    Among all rules whose effective_date <= `effective`, pick the one with the
    latest effective_date; break ties by highest precedence. Addendums that
    supersede an older rule win because they carry a later effective_date.
    """
    candidates = [
        r for r in RULES
        if r.effective_date <= effective
        and (doc_id is None or r.doc_id == doc_id)
        and (section is None or r.section == section)
    ]
    if not candidates:
        return None
    # Latest effective date first, then highest precedence.
    candidates.sort(key=lambda r: (r.effective_date, r.precedence), reverse=True)
    return candidates[0]


# ---------------------------------------------------------------------------
# Deterministic eligibility + amount computation
# ---------------------------------------------------------------------------
def _days_since(dt: datetime, now: datetime) -> int:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return max(0, (now - dt).days)


def compute_eligibility(
    order: OrderOut,
    account: AccountOut,
    shipment: ShipmentOut | None,
    refunds: list,
    now: datetime | None = None,
    region: str = "US",
) -> EligibilityResult:
    """Compute refund eligibility and amount. Pure function, no side effects."""
    now = now or datetime.now(timezone.utc)
    today = now.date()
    order_date = order.created_at if order.created_at.tzinfo else order.created_at.replace(tzinfo=timezone.utc)
    age_days = _days_since(order_date, now)

    reasons: list[str] = []
    citations: list[Citation] = []
    eligible = False
    verdict = "escalate"

    # 1) Already refunded?
    completed = [r for r in refunds if r.status in ("completed", "approved", "pending")]
    if completed:
        return EligibilityResult(
            order_id=order.order_id, verdict="not_eligible", eligible=False, amount=0.0,
            currency=order.currency,
            reasons=["Order already has an active or completed refund — duplicate refunds are blocked."],
            computed_by="deterministic_policy_engine",
        )

    # 2) Fraud flag on account notes -> escalate, no refund decision.
    if any(k in (account.customer_notes or "").lower() for k in ("fraud", "chargeback", "dispute")):
        return EligibilityResult(
            order_id=order.order_id, verdict="escalate", eligible=False, amount=0.0,
            currency=order.currency,
            reasons=["Fraud/dispute flag present — escalated to fraud team per POL-950."],
            computed_by="deterministic_policy_engine",
        )

    # 3) Cancellation case.
    if order.status == "cancelled":
        cancellation_rule = resolve_rule(today, doc_id="POL-600")
        eligible = True
        verdict = "eligible"
        reasons.append("Cancelled order — full refund per POL-600 §Pre-shipment Cancellation.")
        citations.append(_cite("POL-600", "Cancellation Policy", "Pre-shipment Cancellation"))
        return EligibilityResult(
            order_id=order.order_id, verdict=verdict, eligible=eligible,
            amount=round(order.amount, 2), currency=order.currency,
            reasons=reasons, policy_citations=citations, refund_pct=1.0,
            computed_by="deterministic_policy_engine",
        )

    # 4) Warranty / defective items get the longer window (POL-300).
    if order.item_condition == "defective":
        window_days = 90
        reasons.append(f"Defective item — 90-day warranty window per POL-300 §Defective Item Returns.")
        citations.append(_cite("POL-300", "Product Warranty Policy", "Defective Item Returns"))
        restocking = 0.0
        if age_days > window_days:
            eligible = False
            verdict = "not_eligible"
            reasons.append(f"Order is {age_days} days old, beyond the {window_days}-day warranty window.")
        else:
            eligible = True
            verdict = "eligible"
            reasons.append(f"Within {window_days}-day warranty window ({age_days} days elapsed).")
    else:
        # 5) Tier-based window (POL-400): Gold/Enterprise get 45 days.
        tier_window = {"Gold": 45, "Enterprise": 45}.get(account.tier, 30)
        if account.tier in ("Gold", "Enterprise"):
            reasons.append(f"{account.tier} tier — {tier_window}-day return window per POL-400 §Extended Return Window.")
            citations.append(_cite("POL-400", "Account Tier Rules", "Extended Return Window"))
        else:
            reasons.append(f"{account.tier} tier — {tier_window}-day standard window.")

        if age_days > tier_window:
            eligible = False
            verdict = "not_eligible"
            reasons.append(f"Order is {age_days} days old, beyond the {tier_window}-day window.")
        else:
            eligible = True
            verdict = "eligible"
            reasons.append(f"Within {tier_window}-day window ({age_days} days elapsed).")

        # Restocking fee (POL-101 addendum) — after 14 days unless defective/Enterprise.
        restocking = 0.0
        restock_rule = resolve_rule(today, doc_id="POL-101")
        if eligible and age_days >= 14:
            if restock_rule and (restock_rule.supersedes == "POL-100" or restock_rule.doc_id == "POL-101"):
                if not (order.item_condition == "defective" or account.tier == "Enterprise"):
                    restocking = round(order.amount * restock_rule.restocking_fee_pct, 2)
                    reasons.append(f"Restocking fee of {int(restock_rule.restocking_fee_pct*100)}% applies after 14 days per POL-101 §Restocking Fee.")
                    citations.append(_cite("POL-101", "Refund Policy Addendum", "Restocking Fee"))

    # 6) Compute deterministic amount.
    amount = round(max(0.0, order.amount - restocking), 2) if eligible else 0.0

    # 7) High-value escalation (POL-900 §Escalation Criteria): refunds > $500
    #    require a human support-agent escalation, not autonomous processing.
    if eligible and amount > 500:
        eligible = False
        verdict = "escalate"
        reasons.append("Refund amount exceeds $500 — escalated to a human support agent per POL-900 §Escalation Criteria.")
        citations.append(_cite("POL-900", "Customer Support Escalation Policy", "Escalation Criteria"))

    return EligibilityResult(
        order_id=order.order_id,
        verdict=verdict,
        eligible=eligible,
        amount=amount,
        currency=order.currency,
        reasons=reasons,
        policy_citations=citations,
        restocking_fee=restocking,
        refund_pct=1.0 if eligible else 0.0,
        computed_by="deterministic_policy_engine",
    )


def _cite(doc_id: str, title: str, section: str) -> Citation:
    from app.schemas import Citation as C
    rule = next((r for r in RULES if r.doc_id == doc_id), None)
    return C(
        doc_id=doc_id, title=title, section=section,
        version=rule.version if rule else "1.0",
        effective_date=datetime.combine(rule.effective_date, datetime.min.time(), tzinfo=timezone.utc)
        if rule else datetime.now(timezone.utc),
    )


def policy_text_for(order: OrderOut, account: AccountOut) -> str:
    """Human-readable deterministic policy summary for the agent to quote verbatim."""
    today = date.today()
    rule = resolve_rule(today)
    if order.item_condition == "defective":
        return (
            f"Under POL-300 §Defective Item Returns, defective items may be returned within 90 days "
            f"of delivery for a full refund, with no restocking fee. (effective {rule.effective_date}, v{rule.version})"
        )
    window = 45 if account.tier in ("Gold", "Enterprise") else 30
    restock = "A 20% restocking fee applies after 14 days per POL-101 §Restocking Fee (waived for Enterprise tier or defective items)." if True else ""
    return (
        f"Under POL-400 §Extended Return Window, {account.tier} tier orders are returnable within {window} days. "
        f"Under POL-101 §Restocking Fee, a 20% restocking fee applies to returns after 14 days unless the item "
        f"is defective or the customer is Enterprise tier. (addendum effective 2025-06-01, supersedes POL-100 §Refund Eligibility)"
    )
