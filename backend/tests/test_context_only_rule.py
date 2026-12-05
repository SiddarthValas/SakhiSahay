"""Context changes how a message is read, but never triggers triage on its own."""

from __future__ import annotations

from app.triage import TriageContext, assess


def test_tracker_context_alone_does_not_trigger_triage():
    heavy_today = TriageContext(recent_signals=[("heavy_bleeding", "tracker: heavy bleeding logged today")])
    late = TriageContext(period_late_days=30)
    pregnant = TriageContext(pregnant=True)
    for ctx in (heavy_today, late, pregnant):
        r = assess("Which foods are rich in iron?", ctx, use_semantic=False)
        assert r.level == "ROUTINE" and r.category is None
        assert any(h.source == "context" for h in r.signals)  # still recorded for "why this decision"


def test_context_still_escalates_what_the_user_says():
    heavy_today = TriageContext(recent_signals=[("heavy_bleeding", "tracker: heavy bleeding logged today")])
    assert assess("Mujhe chakkar aa rahe hain", heavy_today, use_semantic=False).level == "EMERGENCY_NOW"
    assert assess("I have some spotting since this morning", TriageContext(pregnant=True), use_semantic=False).level == "SAME_DAY"
