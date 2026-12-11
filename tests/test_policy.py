from app.policy import decide
from app.schemas import Category, Priority, Sentiment, Triage


def t(**kw):
    base = dict(category=Category.how_to, priority=Priority.p4, sentiment=Sentiment.neutral,
                summary="s", suggested_reply="r", confidence=0.9)
    base.update(kw)
    return Triage(**base)


def test_small_refund_is_routed_not_escalated(monkeypatch):
    monkeypatch.setenv("REFUND_AUTO_LIMIT", "50")
    d = decide(t(category=Category.refund, priority=Priority.p2, refund_amount=29))
    assert not d.needs_human and d.route_to == "billing"


def test_large_refund_needs_human(monkeypatch):
    monkeypatch.setenv("REFUND_AUTO_LIMIT", "50")
    d = decide(t(category=Category.refund, priority=Priority.p2, refund_amount=480))
    assert d.needs_human and "auto limit" in d.reasons[0]


def test_refund_without_amount_needs_human():
    assert decide(t(category=Category.refund, priority=Priority.p2)).needs_human


def test_p1_goes_to_on_call():
    d = decide(t(category=Category.bug, priority=Priority.p1))
    assert d.needs_human and d.route_to == "on-call"


def test_angry_needs_human():
    assert decide(t(sentiment=Sentiment.angry)).needs_human


def test_low_confidence_needs_human():
    assert decide(t(confidence=0.3)).needs_human


def test_only_simple_how_to_auto_replies():
    assert decide(t()).auto_reply_allowed
    assert not decide(t(category=Category.bug, priority=Priority.p3)).auto_reply_allowed
