"""Build the triage context from the user's own tracker records (cycle-aware triage).

The same message can need very different care depending on where the user is
in her cycle: "sharp pain on one side" is usually period pain, but with a
period three weeks late it matches the NHS ectopic-pregnancy warning
combination. This module turns stored records into that context:

  * period_late_days - days past the expected start of the next period.
    Expected = the user's own median cycle length once she has logged at least
    2 complete cycles (3 period starts); otherwise the NHS upper limit of a
    normal cycle (35 days), so a short history does not make periods "late"
    too early.
  * recent_signals   - symptoms logged today or yesterday that are triage
    signals themselves (heavy bleeding, spotting, nausea).

Not inferred: anything from records older than STALE_AFTER_DAYS (she may have
stopped tracking, reached menopause or become pregnant), a "late" period while
a period is ongoing, or lateness for a user who declared she is pregnant or
postpartum (lateness is then expected and meaningless).

Privacy: this context stays inside the server-side safety check. It is shown
to the user in "why this decision" and is never sent to the language model
unless she separately opts in to sharing her tracker summary.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.db import models
from app.services import tracker_service
from app.services.insights_service import MIN_CYCLES_FOR_LENGTH, compute_stats
from app.triage import TriageContext

NHS_LONGEST_NORMAL_CYCLE = 35  # NHS: cycles from 21 to 35 days are normal
STALE_AFTER_DAYS = 120
RECENT_SYMPTOM_DAYS = 1  # today and yesterday

# Tracker symptom keys that are triage signals in their own right.
TRACKER_SIGNALS = {
    "heavy_bleeding": ("heavy_bleeding", "tracker: heavy bleeding logged"),
    "spotting": ("bleeding", "tracker: spotting logged"),
    "nausea": ("sick", "tracker: nausea logged"),
}


def context_from_records(
    periods: list[models.PeriodRecord],
    symptoms: list[models.SymptomRecord],
    life_stage: str | None = None,
    today: date | None = None,
) -> TriageContext:
    today = today or date.today()
    ctx = TriageContext(
        pregnant=True if life_stage == "pregnant" else (False if life_stage == "not_pregnant" else None),
        postpartum=life_stage == "postpartum",
    )
    if life_stage:
        ctx.reasons.append(f"life stage you selected: {life_stage.replace('_', ' ')}")

    stats = compute_stats(periods, today)
    since = stats.days_since_last_period_start
    ongoing = any(p.end_date is None and (today - p.start_date).days <= 10 for p in periods)
    if since is not None and not ctx.pregnant and not ctx.postpartum and not ongoing and since <= STALE_AFTER_DAYS:
        if stats.completed_cycles >= MIN_CYCLES_FOR_LENGTH and stats.median_cycle_length:
            expected = float(stats.median_cycle_length)
            basis = "your usual cycle"
        else:
            expected = float(NHS_LONGEST_NORMAL_CYCLE)
            basis = "the longest normal cycle (NHS, 35 days)"
        late = int(since - expected)
        if late > 0:
            ctx.period_late_days = late
            ctx.expected_cycle_days = expected
            ctx.reasons.append(f"tracker: period {late} days late compared with {basis}")

    cutoff = today - timedelta(days=RECENT_SYMPTOM_DAYS)
    seen: set[str] = set()
    for s in symptoms:
        if s.record_date >= cutoff and s.symptom in TRACKER_SIGNALS and s.symptom not in seen:
            seen.add(s.symptom)
            signal, evidence = TRACKER_SIGNALS[s.symptom]
            day = "today" if s.record_date == today else "yesterday"
            ctx.recent_signals.append((signal, f"{evidence} {day}"))
    # An ongoing period logged with heavy flow counts as heavy bleeding now.
    if "heavy_bleeding" not in seen and any(p.end_date is None and p.flow == "heavy" and (today - p.start_date).days <= 10 for p in periods):
        ctx.recent_signals.append(("heavy_bleeding", "tracker: current period logged as heavy"))
    return ctx


def build_triage_context(db: Session, user_id: str, life_stage: str | None = None, today: date | None = None) -> TriageContext:
    today = today or date.today()
    return context_from_records(
        tracker_service.list_periods(db, user_id),
        tracker_service.list_symptoms(db, user_id, start=today - timedelta(days=RECENT_SYMPTOM_DAYS)),
        life_stage,
        today,
    )
