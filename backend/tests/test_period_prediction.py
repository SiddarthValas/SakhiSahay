"""Next-period prediction: model behaviour, statuses, symptom hint, API."""
from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.cycles.forecast import build_prediction
from app.cycles.predictor import clean_history, load_prior, predict_next

TODAY = date(2026, 12, 4)
PRIOR = load_prior()


def periods_from_lengths(lengths, last_start, ongoing=False):
    starts = [last_start]
    for n in reversed(lengths):
        starts.insert(0, starts[0] - timedelta(days=n))
    out = [SimpleNamespace(start_date=s, end_date=s + timedelta(days=4), flow="medium") for s in starts]
    if ongoing:
        out[-1].end_date = None
    return out


def sym(day, key):
    return SimpleNamespace(record_date=day, symptom=key)


# ------------------------------------------------------------------ model

def test_prior_is_plausible():
    assert 27 <= PRIOR.mu0 <= 32
    assert PRIOR.tau2 > 0 and PRIOR.sigma2 > 0 and 1.0 < PRIOR.z80 < 2.0


def test_no_history_falls_back_to_population():
    p = predict_next([], PRIOR)
    assert p.mean == pytest.approx(PRIOR.mu0)
    assert p.personal_weight == 0 and p.n_used == 0


def test_regular_user_gets_her_own_length_and_a_narrow_range():
    p = predict_next([26] * 8, PRIOR)
    assert 26 <= p.mean < 26.6
    assert p.high - p.low < 8


def test_more_history_means_more_personal_weight():
    w = [predict_next([34] * n, PRIOR).personal_weight for n in (1, 3, 8)]
    assert w[0] < w[1] < w[2]


def test_irregular_user_gets_a_wider_range():
    regular = predict_next([29, 29, 30, 29, 28, 29], PRIOR)
    irregular = predict_next([24, 35, 27, 38, 25, 33], PRIOR)
    assert irregular.high - irregular.low > regular.high - regular.low


def test_missed_log_does_not_drag_the_estimate():
    # a 58-day "cycle" is almost certainly a forgotten log between two periods
    clean, excluded = clean_history([28, 29, 58, 28, 29])
    assert 58 not in clean and excluded == 1
    p = predict_next([28, 29, 58, 28, 29], PRIOR)
    assert p.mean < 30


def test_impossible_lengths_ignored():
    clean, excluded = clean_history([3, 28, 200, 29])
    assert clean == [28, 29] and excluded == 2


# ------------------------------------------------------------------ forecast / status

def test_no_periods_or_stale_history_gives_no_prediction():
    assert build_prediction([], [], TODAY) is None
    old = periods_from_lengths([28, 28], TODAY - timedelta(days=200))
    assert build_prediction(old, [], TODAY) is None


@pytest.mark.parametrize(
    "days_since,expected",
    [(5, "upcoming"), (28, "due"), (45, "later_than_usual")],
)
def test_status_follows_the_range(days_since, expected):
    ps = periods_from_lengths([28] * 6, TODAY - timedelta(days=days_since))
    pred = build_prediction(ps, [], TODAY)
    assert pred.status == expected
    assert pred.window_start <= pred.predicted_start <= pred.window_end


def test_ongoing_period_status():
    ps = periods_from_lengths([28] * 3, TODAY - timedelta(days=2), ongoing=True)
    assert build_prediction(ps, [], TODAY).status == "period_now"


def test_symptoms_add_a_hint_but_never_move_the_dates():
    ps = periods_from_lengths([28] * 6, TODAY - timedelta(days=25))
    plain = build_prediction(ps, [], TODAY)
    with_sym = build_prediction(ps, [sym(TODAY, "breast_tenderness"), sym(TODAY - timedelta(days=1), "bloating")], TODAY)
    assert plain.symptom_hint is None
    assert "breast tenderness" in with_sym.symptom_hint and "bloating" in with_sym.symptom_hint
    assert (with_sym.predicted_start, with_sym.window_start, with_sym.window_end) == (
        plain.predicted_start, plain.window_start, plain.window_end,
    )


def test_no_hint_far_from_the_period_or_for_unrelated_symptoms():
    ps = periods_from_lengths([28] * 6, TODAY - timedelta(days=5))
    assert build_prediction(ps, [sym(TODAY, "cramps")], TODAY).symptom_hint is None
    ps2 = periods_from_lengths([28] * 6, TODAY - timedelta(days=25))
    assert build_prediction(ps2, [sym(TODAY, "anxiety")], TODAY).symptom_hint is None


def test_first_period_only_uses_population_and_says_so():
    ps = periods_from_lengths([], TODAY - timedelta(days=10))
    pred = build_prediction(ps, [], TODAY)
    assert pred.cycles_used == 0 and "No completed cycle yet" in pred.basis


# ------------------------------------------------------------------ API

def test_insights_endpoint_returns_prediction(client):
    today = date.today()
    for k in (3, 2, 1):
        start = today - timedelta(days=28 * k + 3)
        r = client.post("/api/tracker/periods", json={"start_date": start.isoformat(), "end_date": (start + timedelta(days=4)).isoformat()})
        assert r.status_code in (200, 201), r.text
    body = client.get("/api/insights").json()
    pred = body["prediction"]
    assert pred["cycles_used"] == 2
    assert pred["status"] in ("upcoming", "due", "later_than_usual")
    assert date.fromisoformat(pred["window_start"]) <= date.fromisoformat(pred["predicted_start"])


# ------------------------------------------------------------------ in-cycle updates

def test_positive_ovulation_test_sets_date_from_luteal_phase():
    last = TODAY - timedelta(days=20)
    ps = periods_from_lengths([34] * 4, last)          # history alone says about day 34
    test_day = last + timedelta(days=15)               # cycle day 16
    pred = build_prediction(ps, [sym(test_day, "ovulation_test_positive")], TODAY)
    assert pred.method == "ovulation"
    expected = last + timedelta(days=round(16 + PRIOR.luteal_mu))
    assert abs((pred.predicted_start - expected).days) <= 1
    assert (pred.window_end - pred.window_start).days <= 6   # much narrower than history alone
    assert "ovulation test" in pred.basis


def test_her_own_luteal_length_is_learned_from_past_tests():
    last = TODAY - timedelta(days=20)
    ps = periods_from_lengths([30] * 4, last)
    starts = sorted(p.start_date for p in ps)
    # in every earlier cycle the period came 11 days after cycle day 19 (luteal 11, shorter than typical)
    past = [sym(a + timedelta(days=18), "ovulation_test_positive") for a in starts[:-1]]
    now = sym(last + timedelta(days=15), "ovulation_test_positive")
    with_history = build_prediction(ps, past + [now], TODAY)
    without = build_prediction(ps, [now], TODAY)
    assert with_history.predicted_start < without.predicted_start


def test_early_or_previous_cycle_tests_are_ignored():
    last = TODAY - timedelta(days=10)
    ps = periods_from_lengths([28] * 4, last)
    early = sym(last + timedelta(days=2), "ovulation_test_positive")      # cycle day 3: not plausible
    previous = sym(last - timedelta(days=12), "ovulation_test_positive")  # belongs to the last cycle
    assert build_prediction(ps, [early, previous], TODAY).method == "history"


def test_late_period_moves_the_estimate_forward():
    last = TODAY - timedelta(days=32)
    ps = periods_from_lengths([28] * 6, last)
    pred = build_prediction(ps, [], TODAY)
    assert pred.status == "later_than_usual" and pred.method == "late_update"
    assert pred.predicted_start >= TODAY and pred.days_until >= 0
    assert pred.window_start <= pred.predicted_start <= pred.window_end


def test_on_time_cycle_is_not_re_forecast():
    ps = periods_from_lengths([28] * 6, TODAY - timedelta(days=20))
    assert build_prediction(ps, [], TODAY).method == "history"


def test_condition_on_late_is_monotone():
    from app.cycles.predictor import condition_on_late

    p = predict_next([28] * 6, PRIOR)
    a = condition_on_late(p, 30, PRIOR)
    b = condition_on_late(p, 34, PRIOR)
    assert a.mean <= b.mean and a.mean >= 30 and b.low >= 34


def test_far_beyond_every_training_cycle_gives_no_new_date():
    ps = periods_from_lengths([28] * 6, TODAY - timedelta(days=50))
    pred = build_prediction(ps, [], TODAY)
    assert pred.status == "later_than_usual" and pred.method == "history"   # the UI then shows no date


def test_ovulation_forecast_never_shows_a_passed_date():
    from datetime import date as d

    ps = [SimpleNamespace(start_date=x, end_date=x + timedelta(days=4), flow="medium")
          for x in (d(2026, 9, 10), d(2026, 10, 8), d(2026, 11, 5))]
    pred = build_prediction(ps, [sym(d(2026, 11, 21), "ovulation_test_positive")], d(2026, 12, 7))
    assert pred.method == "ovulation" and pred.predicted_start >= d(2026, 12, 7) and pred.days_until >= 0
    assert "not home strips" in pred.basis
