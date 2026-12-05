"""One-page summary a woman can show a doctor (or upload to eSanjeevani as a report).

Built on demand from her own records and never stored. She chooses the time
window and which sections to include. Every "worth discussing" point is a
plain fact checked against a public threshold, stated with that threshold.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, median

from app.cycles.forecast import build_prediction
from app.db import models
from app.schemas.summary import CheckRow, CycleSection, Flag, PeriodRow, SummaryRequest, SymptomRow, VisitSummary
from app.schemas.tracker import SYMPTOM_CATALOGUE

LABEL = {s["key"]: s["label"] for s in SYMPTOM_CATALOGUE}
MOOD = {s["key"] for s in SYMPTOM_CATALOGUE if s["group"] == "mood"}
ANEMIA_TEXT = {"no_clear_signs": "low model score", "consider_test": "intermediate model score", "get_tested": "elevated model score"}
PCOS_TEXT = {"low": "low likelihood", "moderate": "some signs", "high": "answers similar to women with PCOS"}


def build_summary(
    req: SummaryRequest,
    periods: list[models.PeriodRecord],
    symptoms: list[models.SymptomRecord],
    anemia: list[models.AnemiaScreen],
    pcos: list[models.PcosCheck],
    today: date | None = None,
) -> VisitSummary:
    today = today or date.today()
    since = today - timedelta(days=round(req.months * 30.4))
    flags: list[Flag] = []

    cycles = None
    if req.include_cycles:
        ps = sorted((p for p in periods if p.start_date >= since), key=lambda p: p.start_date)
        starts = [p.start_date for p in ps]
        lengths = [(b - a).days for a, b in zip(starts, starts[1:])]
        days = [(p.end_date - p.start_date).days + 1 for p in ps if p.end_date]
        odd = [n for n in lengths if n < 21 or n > 35]
        heavy = sum(1 for p in ps if p.flow == "heavy")
        rows = [
            PeriodRow(
                start=p.start_date,
                end=p.end_date,
                days=(p.end_date - p.start_date).days + 1 if p.end_date else None,
                flow=p.flow,
                cycle_length=lengths[i] if i < len(lengths) else None,
            )
            for i, p in enumerate(ps)
        ]
        prediction = build_prediction(ps, [], today)  # A shared cycle forecast needs dates only.
        cycles = CycleSection(
            periods_logged=len(ps),
            last_period_start=starts[-1] if starts else None,
            median_cycle_length=float(median(lengths)) if lengths else None,
            shortest_cycle=min(lengths) if lengths else None,
            longest_cycle=max(lengths) if lengths else None,
            cycles_outside_21_35=len(odd),
            average_period_days=round(mean(days), 1) if days else None,
            longest_period_days=max(days) if days else None,
            heavy_flow_periods=heavy,
            periods=rows[::-1],
            prediction=prediction,
        )
        if odd:
            flags.append(Flag(text=f"{len(odd)} of {len(lengths)} cycles outside 21-35 days ({', '.join(map(str, odd))} days)",
                              basis="NHS: cycles of 21-35 days are normal; 2023 International PCOS Guideline uses the same range"))
        if days and max(days) > 7:
            flags.append(Flag(text=f"Period lasting {max(days)} days", basis="NHS heavy periods: bleeding for more than 7 days"))
        if heavy:
            flags.append(Flag(text=f"{heavy} period(s) logged as heavy flow", basis="Heavy periods are a common cause of iron-deficiency anaemia (NHS)"))
        if prediction and prediction.status == "later_than_usual":
            flags.append(Flag(text=f"Current period later than her usual range (expected by {prediction.window_end:%d %b})",
                              basis="SakhiSahay prediction range from her own cycles"))

    sym_rows = None
    if req.include_symptoms:
        by: dict[str, set[date]] = defaultdict(set)
        sev: dict[str, int] = {}
        for s in symptoms:
            if s.record_date < since or (not req.include_mood_symptoms and s.symptom in MOOD):
                continue
            by[s.symptom].add(s.record_date)
            if s.severity:
                sev[s.symptom] = max(sev.get(s.symptom, 0), s.severity)
        sym_rows = sorted(
            (SymptomRow(symptom=LABEL.get(k, k), days=len(v), max_severity=sev.get(k)) for k, v in by.items()),
            key=lambda r: -r.days,
        )

    checks = None
    if req.include_checks:
        checks = []
        recent_a = [a for a in anemia if a.created_at.date() >= since]
        recent_p = [p for p in pcos if p.created_at.date() >= since]
        if recent_a:
            a = max(recent_a, key=lambda r: r.created_at)
            checks.append(CheckRow(check="Anaemia eye check (historical research result)", date=a.created_at.date(), result=ANEMIA_TEXT[a.outcome]))
        if recent_p:
            p = max(recent_p, key=lambda r: r.created_at)
            checks.append(CheckRow(check="PCOS self-check", date=p.created_at.date(), result=PCOS_TEXT[p.zone]))
            if p.zone != "low":
                flags.append(Flag(text=f"PCOS self-check: {PCOS_TEXT[p.zone]}", basis="Screening questionnaire; diagnosis needs a clinician"))

    why = (
        "Cycle and reproductive-health findings are best reviewed by a gynaecologist." if flags
        else "A gynaecologist is the usual doctor for period and reproductive-health questions."
    )

    return VisitSummary(
        generated_on=today,
        covers_from=since,
        covers_to=today,
        reason=(req.reason or "").strip() or None,
        questions=[q.strip() for q in req.questions if q.strip()],
        suggested_specialist="gynecologist",
        specialist_reason=why,
        flags=flags,
        cycles=cycles,
        symptoms=sym_rows,
        checks=checks,
    )
