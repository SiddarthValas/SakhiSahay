"""Cycle-aware triage: the tracker supplies "period X days late" and recent symptoms to the safety check."""

from __future__ import annotations

from datetime import date, timedelta

from app.db import models
from app.services.triage_context import NHS_LONGEST_NORMAL_CYCLE, STALE_AFTER_DAYS, context_from_records
from app.triage import assess

TODAY = date(2026, 12, 4)


def _period(days_ago: int, length: int | None = 5, flow: str | None = "medium") -> models.PeriodRecord:
    start = TODAY - timedelta(days=days_ago)
    return models.PeriodRecord(
        user_id="u", start_date=start, end_date=None if length is None else start + timedelta(days=length - 1), flow=flow
    )


def _symptom(days_ago: int, key: str) -> models.SymptomRecord:
    return models.SymptomRecord(user_id="u", record_date=TODAY - timedelta(days=days_ago), symptom=key)


def _ctx(periods, symptoms=(), stage=None):
    return context_from_records(list(periods), list(symptoms), stage, TODAY)


def test_late_period_uses_personal_median_cycle():
    # Starts 105, 77, 49 days ago -> usual cycle 28 days -> 21 days late today.
    ctx = _ctx([_period(105), _period(77), _period(49)])
    assert ctx.period_late_days == 21 and ctx.expected_cycle_days == 28
    assert any("21 days late" in r for r in ctx.reasons)


def test_short_history_falls_back_to_nhs_35_days():
    assert _ctx([_period(30)]).period_late_days is None  # not late against 35 days
    ctx = _ctx([_period(50)])
    assert ctx.period_late_days == 50 - NHS_LONGEST_NORMAL_CYCLE and ctx.expected_cycle_days == NHS_LONGEST_NORMAL_CYCLE


def test_no_lateness_inferred_when_unreliable():
    assert _ctx([_period(STALE_AFTER_DAYS + 30)]).period_late_days is None  # stale records
    assert _ctx([_period(80), _period(52), _period(3, length=None)]).period_late_days is None  # period ongoing
    ctx = _ctx([_period(105), _period(77), _period(49)], stage="pregnant")
    assert ctx.pregnant is True and ctx.period_late_days is None  # lateness is expected in pregnancy


def test_context_flips_the_same_message():
    msg = "Pet mein ek taraf tez dard hai"
    assert assess(msg, _ctx([]), use_semantic=False).level == "SEE_DOCTOR"
    r = assess(msg, _ctx([_period(105), _period(77), _period(49)]), use_semantic=False)
    assert (r.level, r.category) == ("SAME_DAY", "possible_ectopic")
    assert any(h.source == "context" and "days late" in h.evidence for h in r.signals)


def test_declared_not_pregnant_suppresses_missed_period():
    ctx = _ctx([_period(105), _period(77), _period(49)], stage="not_pregnant")
    assert ctx.period_late_days == 21
    assert assess("Pet mein ek taraf tez dard hai", ctx, use_semantic=False).level == "SEE_DOCTOR"


def test_recent_tracker_symptoms_become_signals():
    ctx = _ctx([], [_symptom(0, "heavy_bleeding"), _symptom(1, "nausea"), _symptom(5, "spotting")])
    assert [s for s, _ in ctx.recent_signals] == ["heavy_bleeding", "sick"]  # spotting 5 days ago is too old
    r = assess("Mujhe chakkar aa rahe hain", ctx, use_semantic=False)
    assert (r.level, r.category) == ("EMERGENCY_NOW", "heavy_bleeding_shock")
    assert assess("Mujhe chakkar aa rahe hain", _ctx([]), use_semantic=False).level == "ROUTINE"


def test_ongoing_heavy_period_counts_as_heavy_bleeding():
    ctx = _ctx([_period(2, length=None, flow="heavy")])
    assert ("heavy_bleeding", "tracker: current period logged as heavy") in ctx.recent_signals


# ---- API: the tracker reaches triage without the user selecting anything ----------------------


def _d(days_ago: int) -> str:
    return (date.today() - timedelta(days=days_ago)).isoformat()


def test_api_uses_tracker_for_safety_by_default(client):
    assert client.post("/api/tracker/symptoms", json={"record_date": _d(0), "symptom": "heavy_bleeding"}).status_code == 201
    res = client.post("/api/chat", json={"question": "Mujhe chakkar aa rahe hain"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["mode"] == "triage_template" and body["triage"]["category"] == "heavy_bleeding_shock"
    assert any(s["source"] == "context" and "heavy bleeding" in s["evidence"] for s in body["triage"]["signals"])


def test_api_tracker_context_can_be_switched_off(client):
    assert client.post("/api/tracker/symptoms", json={"record_date": _d(0), "symptom": "heavy_bleeding"}).status_code == 201
    res = client.post("/api/chat", json={"question": "Mujhe chakkar aa rahe hain", "use_tracker_for_safety": False})
    # Not an emergency without the tracker, so it goes on to retrieval - and the test index is empty.
    assert res.status_code == 503
