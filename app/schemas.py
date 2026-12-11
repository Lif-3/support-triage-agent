"""Data shapes shared by the API, the classifier and the policy layer."""
from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    billing = "billing"
    refund = "refund"
    bug = "bug"
    how_to = "how_to"
    account_access = "account_access"
    feature_request = "feature_request"
    other = "other"


class Priority(str, Enum):
    p1 = "P1"  # outage, security, data loss, many users blocked
    p2 = "P2"  # one customer blocked, money at stake
    p3 = "P3"  # degraded but workable
    p4 = "P4"  # question or idea


class Sentiment(str, Enum):
    angry = "angry"
    negative = "negative"
    neutral = "neutral"
    positive = "positive"


class TicketIn(BaseModel):
    subject: str = Field(..., max_length=300)
    body: str = Field(..., max_length=20_000)
    customer_email: str | None = None
    channel: str = "email"


class Triage(BaseModel):
    """What the model returns. Validated by the SDK against this schema."""

    category: Category
    priority: Priority
    sentiment: Sentiment
    summary: str = Field(description="One sentence, plain English, what the customer needs")
    order_id: str | None = Field(default=None, description="Order or invoice id if the ticket names one")
    refund_amount: float | None = Field(default=None, description="Amount the customer asks back, if any")
    suggested_reply: str = Field(description="Draft reply for a support agent to review. Never promises refunds.")
    confidence: float = Field(ge=0, le=1)


class Decision(BaseModel):
    """What the code decides from the triage. The model never makes this call."""

    route_to: str
    needs_human: bool
    reasons: list[str]
    auto_reply_allowed: bool


class TriageResult(BaseModel):
    id: int
    ticket: TicketIn
    triage: Triage
    decision: Decision
    status: str
    model: str
    latency_ms: int
