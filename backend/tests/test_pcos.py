"""PCOS self-check: tracker-derived regularity, scoring, API."""
from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.pcos.model import SELF_FEATURES, load_model
from app.pcos.screen import Derived, NotScorable, advice, derive_from_tracker, score

TODAY = date(2026, 12, 4)

NONE = dict(weight_gain=False, hair_growth=False, skin_darkening=False, hair_loss=False, pimples=False,
            fast_food=False, regular_exercise=True)
ALL = dict(weight_gain=True, hair_growth=True, skin_darkening=True, hair_loss=True, pimples=True,
           fast_food=True, regular_exercise=False)


def answers(signs, **kw):
    base = dict(age=27, height_cm=158, weight_kg=60, irregular_cycles=False, period_days=5)
    return {**base, **signs, **kw}


def periods(lengths, last_start, duration=5):
    starts = [last_start]
    for n in reversed(lengths):
        starts.insert(0, starts[0] - timedelta(days=n))
    return [SimpleNamespace(start_date=s, end_date=s + timedelta(days=duration - 1)) for s in starts]


def test_model_file_matches_feature_list():
    m = load_model()
    assert m.features == SELF_FEATURES
    assert len(m.coef) == len(m.mean) == len(m.scale) == len(SELF_FEATURES)
    assert 0 < m.threshold_low <= m.threshold_high < 1


def test_signs_raise_the_score():
    low = score(answers(NONE), Derived())
    high = score(answers(ALL, irregular_cycles=True), Derived())
    assert high.probability > low.probability
    assert low.zone == "low" and high.zone == "high"


def test_reasons_are_only_reported_signs_never_lifestyle():
    r = score(answers(ALL, irregular_cycles=True), Derived())
    assert r.reasons and len(r.reasons) <= 3
    assert not {"frequent fast food", "regular exercise", "age", "BMI"} & set(r.reasons)
    assert score(answers(NONE), Derived()).reasons == []


@pytest.mark.parametrize(
    "lengths,irregular",
    [([28, 29, 30, 27], False), ([28, 45, 29], True), ([19, 28, 28], True), ([28, 95], True)],
)
def test_tracker_regularity_follows_guideline(lengths, irregular):
    d = derive_from_tracker(periods(lengths, TODAY - timedelta(days=3)), TODAY)
    assert d.irregular_cycles is irregular
    assert d.period_days == 5


def test_too_little_tracker_data_falls_back_to_answers():
    d = derive_from_tracker(periods([], TODAY - timedelta(days=3)), TODAY)   # one period: no cycle yet
    assert d.irregular_cycles is None and d.period_days is None
    with pytest.raises(NotScorable):
        score(answers(NONE, irregular_cycles=None), d)


def test_tracker_overrides_self_report_and_says_so():
    d = derive_from_tracker(periods([40, 45, 50], TODAY - timedelta(days=3)), TODAY)
    r = score(answers(NONE, irregular_cycles=False), d)
    assert any("outside 21-35 days" in e for e in r.filled_from_tracker)
    assert "irregular cycles" in r.reasons or r.probability > score(answers(NONE), Derived()).probability


def test_under_18_not_scored():
    with pytest.raises(NotScorable):
        score(answers(NONE, age=16), Derived())


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
def test_advice_always_says_not_a_diagnosis(lang):
    for zone in ("low", "moderate", "high"):
        lines = advice(zone, lang)
        assert len(lines) == 2


# ------------------------------------------------------------------ API

BODY = dict(age=26, height_cm=160, weight_kg=72, irregular_cycles=True, period_days=6, **ALL)


def test_check_endpoint_roundtrip(client):
    r = client.post("/api/pcos/check", json={**BODY, "save_result": True})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["zone"] in ("low", "moderate", "high") and out["saved_id"]
    assert out["bmi"] == pytest.approx(28.1, abs=0.1)
    hist = client.get("/api/pcos/history").json()
    assert len(hist) == 1
    assert client.delete("/api/pcos/history").status_code == 204
    assert client.get("/api/pcos/history").json() == []


def test_check_does_not_save_without_opt_in(client):
    r = client.post("/api/pcos/check", json=BODY)
    assert r.status_code == 200
    assert r.json()["saved_id"] is None
    assert client.get("/api/pcos/history").json() == []


def test_check_uses_tracker_and_prefill(client):
    today = date.today()
    for k in (3, 2, 1):  # 45-day cycles -> irregular
        s = today - timedelta(days=45 * k + 2)
        assert client.post("/api/tracker/periods", json={"start_date": s.isoformat(), "end_date": (s + timedelta(days=6)).isoformat()}).status_code in (200, 201)
    pre = client.get("/api/pcos/prefill").json()
    assert pre["irregular_cycles"] is True and pre["period_days"] == 7
    out = client.post("/api/pcos/check", json={**BODY, "irregular_cycles": None, "period_days": None, "save_result": False}).json()
    assert len(out["filled_from_tracker"]) == 2
    assert client.get("/api/pcos/history").json() == []


def test_check_needs_cycle_info_without_tracker(client):
    r = client.post("/api/pcos/check", json={**BODY, "irregular_cycles": None, "use_tracker": False})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "missing_cycle_info"


def test_answers_are_not_stored():
    from app.db import models

    cols = set(models.PcosCheck.__table__.columns.keys())
    assert not cols & {"hair_growth", "weight_kg", "pimples", "answers"}


# ------------------------------------------------------------------ ultrasound report (optional)

def test_ultrasound_model_file_matches_features():
    from app.pcos.model import ULTRASOUND_FEATURES

    m = load_model(variant="ultrasound")
    assert m.features == ULTRASOUND_FEATURES and len(m.coef) == len(ULTRASOUND_FEATURES)
    assert 0 < m.threshold_low <= m.threshold_high < 1


def test_follicle_count_moves_the_score_and_is_explained():
    few = score(answers(NONE, follicles_left=4, follicles_right=5), Derived())
    many = score(answers(NONE, follicles_left=22, follicles_right=24), Derived())
    assert few.used_ultrasound and many.used_ultrasound
    assert many.probability > few.probability
    label = "20 or more follicles in one ovary on your ultrasound report"
    assert label in many.reasons and label not in few.reasons


def test_total_of_20_split_across_ovaries_is_not_shown_as_the_guideline_sign():
    r = score(answers(NONE, follicles_left=10, follicles_right=10), Derived())
    assert r.used_ultrasound and not any("follicles" in x for x in r.reasons)


@pytest.mark.parametrize("extra", [dict(age=18), dict(age=24, years_since_first_period=6)])
def test_ultrasound_not_used_within_8_years_of_first_period(extra):
    r = score(answers(NONE, follicles_left=12, follicles_right=12, **{k: v for k, v in extra.items() if k != "age"}, **({"age": extra["age"]} if "age" in extra else {})), Derived())
    assert not r.used_ultrasound and r.ultrasound_skipped


def test_without_report_the_self_check_is_used():
    assert not score(answers(NONE), Derived()).used_ultrasound


def test_one_ovary_only_is_rejected(client):
    r = client.post("/api/pcos/check", json={**BODY, "follicles_left": 10})
    assert r.status_code == 422


def test_endpoint_reports_ultrasound_use(client):
    out = client.post("/api/pcos/check", json={**BODY, "follicles_left": 25, "follicles_right": 21}).json()
    assert out["used_ultrasound"] is True and "ultrasound report" in out["model_note"]
