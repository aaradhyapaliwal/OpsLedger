"""Strictly typed Pydantic schemas for tools, agent I/O, and API responses."""
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict

# ---------- Shared literals ----------
OrderStatus = Literal["pending", "paid", "shipped", "delivered", "cancelled", "completed"]
ShipmentStatus = Literal["pending", "shipped", "in_transit", "delivered", "cancelled", "failed"]
RefundStatus = Literal["pending", "approved", "completed", "failed", "cancelled"]
Tier = Literal["Standard", "Silver", "Gold", "Enterprise"]
ItemCondition = Literal["new", "used", "defective"]
EligibilityVerdict = Literal["eligible", "not_eligible", "needs_review", "escalate"]

# ---------- Models ----------
class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    customer_id: str
    name: str
    email: str
    tier: Tier
    member_since: datetime
    customer_notes: str = ""


class ShipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    shipment_id: str
    carrier: str
    tracking_number: str
    status: ShipmentStatus
    shipped_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None


class RefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    refund_id: str
    amount: float
    currency: str
    status: RefundStatus
    reason: str
    idempotency_key: str
    created_at: datetime
    completed_at: Optional[datetime] = None


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    order_id: str
    amount: float
    currency: str
    status: OrderStatus
    item_condition: ItemCondition
    item_category: str
    created_at: datetime
    chaos_scenario: str = ""


class OrderLookupResult(BaseModel):
    found: bool
    order: Optional[OrderOut] = None
    account: Optional[AccountOut] = None
    shipment: Optional[ShipmentOut] = None
    refunds: list[RefundOut] = Field(default_factory=list)
    error: Optional[str] = None


# ---------- Tool inputs ----------
class OrderLookupInput(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)
    idempotency_key: Optional[str] = None


class EligibilityInput(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)
    idempotency_key: Optional[str] = None


class RefundExecuteInput(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)
    approval_token: str = Field(min_length=8, max_length=128)
    idempotency_key: str = Field(min_length=8, max_length=128)
    reason: str = Field(default="", max_length=1000)


# ---------- Tool outputs ----------
class Citation(BaseModel):
    doc_id: str
    title: str
    section: str
    version: str
    effective_date: datetime
    quote: str = ""


class EligibilityResult(BaseModel):
    order_id: str
    verdict: EligibilityVerdict
    eligible: bool
    amount: float = 0.0
    currency: str = "USD"
    reasons: list[str] = Field(default_factory=list)
    policy_citations: list[Citation] = Field(default_factory=list)
    restocking_fee: float = 0.0
    refund_pct: float = 0.0
    computed_by: str = "deterministic_policy_engine"


class RefundExecuteResult(BaseModel):
    order_id: str
    refund_id: Optional[str] = None
    status: RefundStatus
    amount: float = 0.0
    currency: str = "USD"
    message: str = ""
    already_refunded: bool = False
    idempotent_replay: bool = False
    needs_compensation: bool = False


# ---------- Agent chat ----------
class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str
    citations: list[Citation] = Field(default_factory=list)
    tool_calls: list[dict] = Field(default_factory=list)
    ts: datetime = Field(default_factory=datetime.utcnow)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str = Field(default="", max_length=128)
    chaos_mode: bool = False


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    citations: list[Citation] = Field(default_factory=list)
    tool_calls: list[dict] = Field(default_factory=list)
    needs_approval: bool = False
    pending_refund: Optional[dict] = None
    escalated: bool = False
    loops_used: int = 0


# ---------- Approval ----------
class ApprovalRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    approval_token: str = Field(min_length=8, max_length=128)
    idempotency_key: str = Field(min_length=8, max_length=128)


class ApprovalPreview(BaseModel):
    session_id: str
    order_id: str
    customer_name: str = ""
    amount: float
    currency: str
    eligibility_status: str
    reasons: list[str] = Field(default_factory=list)
    policy_citations: list[Citation] = Field(default_factory=list)
    approval_token: str
    idempotency_key: str


# ---------- Chaos ----------
class ChaosStatus(BaseModel):
    chaos_mode: bool
    test_order_503: str
    test_order_refund_timeout: str
