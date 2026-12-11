"""Business rules, in plain code so they are testable and auditable.

The LLM labels the ticket; this file decides what happens next. Changing a rule
here never needs a prompt change.
"""
import os

from .schemas import Category, Decision, Priority, Sentiment, Triage

ROUTES = {
    Category.billing: "billing",
    Category.refund: "billing",
    Category.bug: "engineering",
    Category.account_access: "support-tier2",
    Category.how_to: "support-tier1",
    Category.feature_request: "product",
    Category.other: "support-tier1",
}


def decide(t: Triage) -> Decision:
    limit = float(os.getenv("REFUND_AUTO_LIMIT", "50"))
    reasons: list[str] = []

    if t.priority == Priority.p1:
        reasons.append("P1 ticket: page the on-call lead")
    if t.category == Category.refund:
        if t.refund_amount is None:
            reasons.append("Refund request with no amount: a person checks the order")
        elif t.refund_amount > limit:
            reasons.append(f"Refund of ${t.refund_amount:.2f} is over the ${limit:.0f} auto limit")
    if t.sentiment == Sentiment.angry:
        reasons.append("Angry customer: a person replies")
    if t.confidence < 0.6:
        reasons.append(f"Low model confidence ({t.confidence:.2f})")

    needs_human = bool(reasons)
    # Drafts are only ever auto-sent for low-risk how-to questions.
    auto_reply = (not needs_human) and t.category == Category.how_to and t.priority == Priority.p4
    route = "on-call" if t.priority == Priority.p1 else ROUTES[t.category]
    return Decision(route_to=route, needs_human=needs_human, reasons=reasons, auto_reply_allowed=auto_reply)
