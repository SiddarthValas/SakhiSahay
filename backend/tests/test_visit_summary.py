"""Doctor-visit summary and Doctor Connect hand-offs."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from app.schemas.summary import SummaryRequest
from app.services.visit_summary import build_summary

TODAY = date(2026, 12, 4)


def period(start, days=5, flow="medium"):
    return SimpleNamespace(start_date=start, end_date=start + timedelta(days=days - 1), flow=flow)


def regular(n=5, length=28, last=TODAY - timedelta(days=10)):
    return [period(last - timedelta(days=length * k)) for k in range(n - 1, -1, -1)]


def sym(d, key, severity=None):
    return SimpleNamespace(record_date=d, symptom=key, severity=severity)


def screen(outcome=None, zone=None, days_ago=5):
    t = datetime.combine(TODAY - timedelta(days=days_ago), datetime.min.time(), tzinfo=timezone.utc)
    return SimpleNamespace(created_at=t, outcome=outcome, zone=zone)


def test_regular_cycles_no_flags_and_gynaecologist_default():
    s = build_summary(SummaryRequest(), regular(), [], [], [], TODAY)
    assert s.flags == []
    assert s.suggested_specialist == "gynecologist"
    assert s.cycles.median_cycle_length == 28 and s.cycles.cycles_outside_21_35 == 0
    assert s.cycles.periods[0].start > s.cycles.periods[-1].start   # newest first


def test_flags_are_factual_with_their_basis():
    ps = [period(TODAY - timedelta(days=100)), period(TODAY - timedelta(days=55), days=9, flow="heavy"), period(TODAY - timedelta(days=10))]
    s = build_summary(SummaryRequest(), ps, [], [], [], TODAY)
    texts = " ".join(f.text for f in s.flags)
    assert "2 of 2 cycles outside 21-35 days (45, 45 days)" in texts
    assert "Period lasting 9 days" in texts
    assert "heavy flow" in texts
    assert all(f.basis for f in s.flags)


def test_historical_eye_score_is_listed_without_affecting_referral():
    s = build_summary(SummaryRequest(), regular(), [], [screen(outcome="get_tested")], [], TODAY)
    assert s.suggested_specialist == "gynecologist"
    assert s.flags == []
    assert "historical research result" in s.checks[0].check


def test_pcos_flag_sends_to_gynaecologist():
    s = build_summary(SummaryRequest(), regular(), [], [screen(outcome="get_tested")], [screen(zone="high")], TODAY)
    assert s.suggested_specialist == "gynecologist"
    assert any("PCOS" in f.text for f in s.flags)


def test_user_controls_sections_and_mood():
    sy = [sym(TODAY - timedelta(days=2), "anxiety"), sym(TODAY - timedelta(days=3), "cramps", 3), sym(TODAY - timedelta(days=4), "cramps", 2)]
    s = build_summary(SummaryRequest(include_mood_symptoms=False, include_checks=False, include_cycles=False), regular(), sy, [screen(outcome="get_tested")], [], TODAY)
    assert s.cycles is None and s.checks is None
    assert [r.symptom for r in s.symptoms] == ["Cramps"]
    assert s.symptoms[0].days == 2 and s.symptoms[0].max_severity == 3


def test_window_excludes_old_records():
    old = [period(TODAY - timedelta(days=400))]
    s = build_summary(SummaryRequest(months=3), old + regular(n=2), [sym(TODAY - timedelta(days=200), "cramps")], [screen(outcome="get_tested", days_ago=300)], [], TODAY)
    assert s.cycles.periods_logged == 2
    assert s.symptoms == [] and s.checks == []


def test_questions_and_reason_are_cleaned():
    s = build_summary(SummaryRequest(reason="  periods stopped  ", questions=["Is this PCOS?", "  "]), [], [], [], [], TODAY)
    assert s.reason == "periods stopped" and s.questions == ["Is this PCOS?"]


# ------------------------------------------------------------------ API

def test_summary_endpoint(client):
    s = (date.today() - timedelta(days=40)).isoformat()
    client.post("/api/tracker/periods", json={"start_date": s, "end_date": (date.today() - timedelta(days=36)).isoformat(), "flow": "heavy"})
    r = client.post("/api/summary", json={"months": 6, "questions": ["Why so heavy?"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["cycles"]["heavy_flow_periods"] == 1 and body["questions"] == ["Why so heavy?"]


def test_handoff_links(client):
    body = client.get("/api/doctors/options", params={"city": "New Delhi", "specialty": "gynecologist"}).json()
    urls = {o["id"]: o["url"] for o in body["options"]}
    assert urls["esanjeevani"] == "https://esanjeevani.mohfw.gov.in"
    assert urls["practo"] == "https://www.practo.com/new-delhi/gynecologist"
    assert urls["maps"].startswith("https://www.google.com/maps/search/gynaecologist+near+New+Delhi")
    gp = client.get("/api/doctors/options", params={"city": "Dehradun", "specialty": "general-physician"}).json()
    assert any(o["url"] == "https://www.practo.com/dehradun/general-physician" for o in gp["options"])


def test_handoffs_without_city_still_offer_esanjeevani(client):
    body = client.get("/api/doctors/options").json()
    assert [o["id"] for o in body["options"]] == ["esanjeevani"]


def test_helplines(client):
    nums = {h["number"] for h in client.get("/api/doctors/helplines").json()}
    assert {"108", "112", "181", "14416"} <= nums


def test_shared_forecast_respects_mood_and_symptom_choices():
    ps = regular(last=TODAY - timedelta(days=28))
    for include_symptoms in (True, False):
        s = build_summary(SummaryRequest(include_symptoms=include_symptoms, include_mood_symptoms=False),
                          ps, [sym(TODAY, "mood_changes")], [], [], TODAY)
        assert s.cycles.prediction and s.cycles.prediction.symptom_hint is None
        assert "mood changes" not in s.model_dump_json().lower()
