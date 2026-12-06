"""Turn stored period records into a next-period prediction the UI can show.

Symptoms: premenstrual symptoms the user logged recently are shown as a hint
("these often come a few days before a period") but never move the predicted
date. No public dataset combines daily symptoms with long cycle histories, so
a symptom-based shift could not be validated (see docs/evaluation/period-prediction.md).
"""
from __future__ import annotations

from datetime import date, timedelta

from app.cycles.predictor import OVULATION_MIN_DAY, condition_on_late, load_prior, predict_from_ovulation, predict_next, truncate_after
from app.db import models
from app.schemas.insights import FertileWindow, PeriodPrediction
from app.schemas.tracker import SYMPTOM_CATALOGUE

STALE_AFTER_DAYS = 120           # same cut-off as the triage context
ONGOING_MAX_DAYS = 10
SYMPTOM_LOOKBACK_DAYS = 3
SYMPTOM_HINT_LEAD_DAYS = 5       # show the hint from 5 days before the range opens
PREMENSTRUAL = ("cramps", "breast_tenderness", "bloating", "mood_changes", "back_pain", "acne", "cravings", "headache")
LABELS = {s["key"]: s["label"].lower() for s in SYMPTOM_CATALOGUE}
TRAINING_NOTE = "typical cycles from 740 women in two research datasets (Utah Creighton Model; Marquette)"
OVULATION_KEY = "ovulation_test_positive"


def _first_positive(tests: list[date], start: date, before: date) -> date | None:
    """First positive ovulation test in the cycle that began on `start` (ignoring the first days)."""
    earliest = start + timedelta(days=OVULATION_MIN_DAY - 1)
    inside = [d for d in tests if earliest <= d < before]
    return min(inside) if inside else None


def _cycle_day(start: date, day: date) -> int:
    return (day - start).days + 1  # day 1 = first day of the period (Marquette convention)


def _symptom_hint(symptoms: list[models.SymptomRecord], today: date) -> str | None:
    since = today - timedelta(days=SYMPTOM_LOOKBACK_DAYS - 1)
    seen = []
    for s in sorted(symptoms, key=lambda r: r.record_date, reverse=True):
        if s.record_date >= since and s.symptom in PREMENSTRUAL and s.symptom not in seen:
            seen.append(s.symptom)
    if not seen:
        return None
    names = [LABELS.get(k, k) for k in seen[:3]]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return (
        f"You logged {listed} recently. These often come in the few days before a period, so it may be close. "
        "The predicted range is not changed by symptoms."
    )


def build_prediction(
    periods: list[models.PeriodRecord],
    symptoms: list[models.SymptomRecord],
    today: date | None = None,
) -> PeriodPrediction | None:
    today = today or date.today()
    if not periods:
        return None
    starts = sorted(p.start_date for p in periods)
    last = starts[-1]
    if (today - last).days > STALE_AFTER_DAYS:
        return None
    lengths = [(b - a).days for a, b in zip(starts, starts[1:])]
    prior = load_prior()
    pred = predict_next(lengths, prior)
    ongoing = any(p.end_date is None and p.start_date == last and (today - last).days < ONGOING_MAX_DAYS for p in periods)

    # A positive ovulation test this cycle replaces the history-based estimate (next period = ovulation + luteal).
    tests = sorted({s.record_date for s in symptoms if s.symptom == OVULATION_KEY})
    past_luteal = []
    for a, b in zip(starts, starts[1:]):
        t = _first_positive(tests, a, b)
        if t is not None:
            past_luteal.append((b - a).days - _cycle_day(a, t))
    method = "history"
    test_now = None if ongoing else _first_positive(tests, last, today + timedelta(days=1))
    if test_now is not None:
        ovu = predict_from_ovulation(_cycle_day(last, test_now), past_luteal, prior)
        if today <= last + timedelta(days=round(ovu.high)):
            pred, method = ovu, "ovulation"

    w_start = last + timedelta(days=round(pred.low))
    w_end = last + timedelta(days=round(pred.high))
    if ongoing:
        status = "period_now"
    elif today < w_start:
        status = "upcoming"
    elif today <= w_end:
        status = "due"
    else:
        status = "later_than_usual"

    # After a positive test, past the predicted day: the part of the luteal-phase range that is still ahead.
    if not ongoing and method == "ovulation" and (today - last).days > round(pred.mean):
        pred = truncate_after(pred, (today - last).days, prior.luteal_z80)
    # Past the predicted day with no period: move the estimate forward instead of showing a date that has gone.
    if not ongoing and method == "history" and (today - last).days > round(pred.mean):
        late = condition_on_late(pred, (today - last).days, prior)
        if late is not None:
            pred, method = late, "late_update"
            w_start = last + timedelta(days=round(pred.low))
            w_end = last + timedelta(days=round(pred.high))
    predicted = last + timedelta(days=round(pred.mean))

    if method == "ovulation":
        own = f" and {pred.n_used} of your earlier cycles with a logged test" if pred.n_used else ""
        basis = (
            f"Based on your positive ovulation test on {test_now:%d %b}: a period usually starts about two weeks after "
            f"ovulation. This uses typical luteal phases from 159 women's charts (Marquette){own}. In testing on those "
            "charts (ovulation estimated with a fertility monitor, not home strips), the period started within 2 days of "
            "this date 88% of the time. A positive strip shows the hormone surge that usually comes just before "
            "ovulation, so the estimate can be a day or two out."
        )
    elif method == "late_update":
        basis = (
            "Your period has not started by the date this model expected, so the estimate has moved forward, using how "
            f"late periods turned out for {TRAINING_NOTE}. A late period on its own is common."
        )
    elif pred.n_used == 0:
        basis = f"No completed cycle yet, so this uses {TRAINING_NOTE}. Log your next period start for a personal estimate."
    else:
        excl = f" ({pred.n_excluded} unusually long cycle(s) left out)" if pred.n_excluded else ""
        basis = (
            f"Based on {pred.n_used} of your cycles{excl}, blended with {TRAINING_NOTE}. "
            f"Your own history counts for {pred.personal_weight:.0%} of the estimate and grows as you log more. "
            "In testing on women not used for training, the next period started inside this range about 85% of the time."
        )
    hint = None
    if status in ("upcoming", "due") and today >= w_start - timedelta(days=SYMPTOM_HINT_LEAD_DAYS):
        hint = _symptom_hint(symptoms, today)

    return PeriodPrediction(
        predicted_start=predicted,
        window_start=w_start,
        window_end=w_end,
        expected_cycle_length=round(pred.mean, 1),
        days_until=(predicted - today).days,
        status=status,
        cycles_used=pred.n_used,
        cycles_excluded=pred.n_excluded,
        personal_weight=round(pred.personal_weight, 2),
        basis=basis,
        symptom_hint=hint,
        method=method,
    )


def build_fertile_window(
    periods: list[models.PeriodRecord],
    symptoms: list[models.SymptomRecord],
    prediction: PeriodPrediction | None = None,
    today: date | None = None,
) -> FertileWindow | None:
    """Dynamic ovulation and fertile-window estimate adapted to her predicted cycle length.

    Rather than hardcoding cycle day 11 (which only approximates a 28-day cycle),
    ovulation is estimated as expected_cycle_length - luteal_length (~13 days from
    the Marquette prior, personalised when she logs past positive LH tests). The
    fertile window spans 5 days before estimated ovulation through 1 day after.
    """
    today = today or date.today()
    if not periods:
        return None
    starts = sorted(p.start_date for p in periods)
    last = starts[-1]
    if (today - last).days > STALE_AFTER_DAYS:
        return None
    pred = prediction or build_prediction(periods, symptoms, today)
    if pred is None:
        return None

    prior = load_prior()
    tests = sorted({s.record_date for s in symptoms if s.symptom == OVULATION_KEY})
    past_luteal = []
    for a, b in zip(starts, starts[1:]):
        t = _first_positive(tests, a, b)
        if t is not None:
            luteal = (b - a).days - _cycle_day(a, t)
            if 5 <= luteal <= 20:
                past_luteal.append(luteal)

    # Empirical-Bayes luteal length (shrunk toward Marquette population mean ~13 days)
    n_lut = len(past_luteal)
    luteal_est = (
        (prior.luteal_mu / prior.luteal_tau2 + (sum(past_luteal) / prior.luteal_s2 if n_lut else 0.0))
        / (1 / prior.luteal_tau2 + n_lut / prior.luteal_s2)
    )

    test_now = _first_positive(tests, last, today + timedelta(days=1))
    if test_now is not None:
        # Positive LH surge typically precedes ovulation by ~24-36 hours
        est_ovu = test_now + timedelta(days=1)
        win_start = max(last + timedelta(days=5), test_now - timedelta(days=3))
        win_end = test_now + timedelta(days=2)
        status = "confirmed_lh"
        basis = (
            f"Anchored to your positive ovulation (LH) test on {test_now:%d %b}. "
            "Ovulation usually occurs 24 to 36 hours after an LH surge."
        )
        prompt_lh = False
    else:
        ovu_day = max(8, round(pred.expected_cycle_length - luteal_est))
        start_day = max(6, ovu_day - 5)
        end_day = ovu_day + 1
        est_ovu = last + timedelta(days=ovu_day - 1)
        win_start = last + timedelta(days=start_day - 1)
        win_end = last + timedelta(days=end_day - 1)
        if today < win_start:
            status = "upcoming"
        elif today <= win_end:
            status = "active"
        else:
            status = "passed"
        prompt_lh = (today >= win_start - timedelta(days=2)) and (today <= win_end)
        basis = (
            f"Estimated from your predicted {pred.expected_cycle_length:g}-day cycle minus an estimated "
            f"{luteal_est:.1f}-day luteal phase (not a fixed 28-day / day-11 assumption). "
            "Fertile window spans 5 days before through 1 day after estimated ovulation."
        )

    cycle_day_start = _cycle_day(last, win_start)
    cycle_day_end = _cycle_day(last, win_end)
    est_ovu_day = _cycle_day(last, est_ovu)
    days_until_start = (win_start - today).days

    if status == "confirmed_lh":
        planning_note = (
            f"Positive LH test logged on {test_now:%d %b}. Peak fertility is typically on the surge day and the next 1–2 days."
        )
    elif status == "active":
        planning_note = (
            f"You are inside your estimated fertile window (cycle days {cycle_day_start}–{cycle_day_end}). "
            "If you are planning pregnancy, logging an ovulation (LH) test strip can narrow down the exact day."
        )
    elif status == "upcoming":
        planning_note = (
            f"Your estimated fertile window begins around cycle day {cycle_day_start} ({win_start:%d %b}). "
            "If you are planning pregnancy, you can start ovulation (LH) testing 1–2 days beforehand."
        )
    else:
        planning_note = (
            f"Your estimated fertile window for this cycle ({win_start:%d %b}–{win_end:%d %b}) has passed. "
            "Log your next period start when it arrives to update the next cycle's estimate."
        )

    return FertileWindow(
        window_start=win_start,
        window_end=win_end,
        estimated_ovulation=est_ovu,
        cycle_day_start=cycle_day_start,
        cycle_day_end=cycle_day_end,
        estimated_ovulation_day=est_ovu_day,
        status=status,
        days_until_start=days_until_start,
        prompt_lh_test=prompt_lh,
        basis=basis,
        planning_note=planning_note,
    )
