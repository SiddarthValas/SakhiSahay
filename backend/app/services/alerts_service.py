"""Proactive period complication alerts and due notification payloads.

Every alert is derived deterministically from the user's own stored records and
grounded in NHS public thresholds. Nothing here is a diagnosis.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel

from app.db import models
from app.schemas.insights import ComplicationAlert, FertileWindow, PeriodPrediction

NHS_HEAVY_URL = "https://www.nhs.uk/conditions/heavy-periods/"
NHS_IRREGULAR_URL = "https://www.nhs.uk/symptoms/irregular-periods/"
NHS_PAIN_URL = "https://www.nhs.uk/conditions/period-pain/"
NHS_PID_URL = "https://www.nhs.uk/conditions/pelvic-inflammatory-disease-pid/"
NHS_MISSED_URL = "https://www.nhs.uk/conditions/stopped-or-missed-periods/"

RECENT_COMPLICATION_DAYS = 14
RECENT_INFECTION_DAYS = 7


class DueNotification(BaseModel):
    """A notification item ready to display in-app or push to the user's device."""

    id: str
    kind: Literal["period_upcoming", "ovulation_window", "complication_alert"]
    severity: Literal["info", "advisory", "urgent"]
    title: str
    body: str
    action_url: str
    action_label: str


def evaluate_complication_alerts(
    periods: list[models.PeriodRecord],
    symptoms: list[models.SymptomRecord],
    prediction: PeriodPrediction | None,
    today: date | None = None,
) -> list[ComplicationAlert]:
    today = today or date.today()
    alerts: list[ComplicationAlert] = []
    recent_cutoff = today - timedelta(days=RECENT_COMPLICATION_DAYS)
    infection_cutoff = today - timedelta(days=RECENT_INFECTION_DAYS)

    recent_symptoms = [s for s in symptoms if s.record_date >= recent_cutoff]
    recent_keys = {s.symptom for s in recent_symptoms}
    infection_keys = {s.symptom for s in symptoms if s.record_date >= infection_cutoff}

    ordered_periods = sorted(periods, key=lambda p: p.start_date)
    latest_period = ordered_periods[-1] if ordered_periods else None
    ongoing_heavy = bool(
        latest_period
        and latest_period.end_date is None
        and getattr(latest_period, "flow", None) == "heavy"
        and (today - latest_period.start_date).days <= 10
    )

    # 1. Infection warning combination: fever + pelvic pain or unusual discharge
    if "fever" in infection_keys and ({"pelvic_pain", "unusual_discharge"} & infection_keys):
        alerts.append(
            ComplicationAlert(
                id="infection_warning",
                severity="urgent",
                category="infection",
                title="Fever with pelvic pain or unusual discharge",
                message=(
                    "You recently logged fever alongside pelvic pain or unusual discharge. "
                    "NHS notes that fever with lower tummy pain or unusual discharge can be a sign of a pelvic infection "
                    "that needs prompt medical treatment."
                ),
                recommended_action="See a doctor today or use Doctor Connect (free eSanjeevani OPD).",
                source_url=NHS_PID_URL,
                source_label="NHS - Pelvic inflammatory disease",
            )
        )

    # 2. Heavy bleeding + dizziness/faintness (possible significant blood loss / anaemia)
    has_heavy = "heavy_bleeding" in recent_keys or ongoing_heavy
    if has_heavy and "dizziness" in recent_keys:
        alerts.append(
            ComplicationAlert(
                id="heavy_bleeding_dizziness",
                severity="urgent",
                category="bleeding",
                title="Heavy bleeding with dizziness or faintness",
                message=(
                    "You logged heavy bleeding together with dizziness or faintness. "
                    "Feeling faint, dizzy, or unusually breathless with heavy bleeding needs prompt clinical review."
                ),
                recommended_action="Seek same-day medical care; if you feel faint or soak through pads hourly, call 108.",
                source_url=NHS_HEAVY_URL,
                source_label="NHS - Heavy periods",
            )
        )

    # 3. Large blood clots or severe heavy bleeding
    severe_heavy = any(s.symptom == "heavy_bleeding" and (s.severity or 0) >= 3 for s in recent_symptoms)
    if "blood_clots" in recent_keys or severe_heavy:
        alerts.append(
            ComplicationAlert(
                id="heavy_bleeding_clots",
                severity="advisory",
                category="bleeding",
                title="Heavy bleeding or large blood clots logged",
                message=(
                    "Passing large clots or having severe heavy bleeding can lead to iron-deficiency anaemia "
                    "and is a recognised reason to speak with a gynaecologist."
                ),
                recommended_action="Prepare a Doctor Visit Summary and ask about a haemoglobin / iron check.",
                source_url=NHS_HEAVY_URL,
                source_label="NHS - Heavy periods",
            )
        )

    # 4. Prolonged bleeding (> 7 days) on latest period
    if latest_period:
        if latest_period.end_date is not None:
            dur = (latest_period.end_date - latest_period.start_date).days + 1
            if dur > 7 and (today - latest_period.end_date).days <= 45:
                alerts.append(
                    ComplicationAlert(
                        id="prolonged_period",
                        severity="advisory",
                        category="bleeding",
                        title=f"Period lasted {dur} days",
                        message=(
                            "NHS notes that periods usually last 2 to 7 days. Bleeding for more than 7 days "
                            "is worth discussing with a doctor, especially if it happens again."
                        ),
                        recommended_action="Mention this in your next gynaecology visit via Doctor Connect.",
                        source_url=NHS_HEAVY_URL,
                        source_label="NHS - Heavy periods",
                    )
                )
        elif 8 <= (today - latest_period.start_date).days + 1 <= 20:
            dur = (today - latest_period.start_date).days + 1
            alerts.append(
                ComplicationAlert(
                    id="ongoing_prolonged_period",
                    severity="advisory",
                    category="bleeding",
                    title=f"Ongoing period is on day {dur}",
                    message=(
                        "Your open period record has passed 7 days. If bleeding is still continuing beyond 7 days, "
                        "NHS suggests getting checked by a doctor."
                    ),
                    recommended_action="Update your end date if bleeding stopped, or consult a doctor if it is still ongoing.",
                    source_url=NHS_HEAVY_URL,
                    source_label="NHS - Heavy periods",
                )
            )

    # 5. Severe pain (severity 3 cramps, back_pain, or pelvic_pain)
    severe_pain = [
        s for s in recent_symptoms
        if s.symptom in ("pelvic_pain", "cramps", "back_pain") and (s.severity == 3 or s.symptom == "pelvic_pain")
    ]
    if severe_pain and "infection_warning" not in {a.id for a in alerts}:
        alerts.append(
            ComplicationAlert(
                id="severe_pain",
                severity="advisory",
                category="pain",
                title="Severe pain logged recently",
                message=(
                    "Severe pelvic pain or cramps that disrupt daily life are not something you have to put up with. "
                    "NHS recommends seeing a doctor if period pain is severe, worsening, or does not improve with standard pain relief."
                ),
                recommended_action="Ask SakhiSahay about warning signs or share your symptom log with a gynaecologist.",
                source_url=NHS_PAIN_URL,
                source_label="NHS - Period pain",
            )
        )

    # 6. Repeated cycles outside 21-35 days
    starts = [p.start_date for p in ordered_periods]
    lengths = [(b - a).days for a, b in zip(starts, starts[1:])]
    recent_lengths = lengths[-4:]
    outside = [n for n in recent_lengths if n < 21 or n > 35]
    if len(outside) >= 2:
        alerts.append(
            ComplicationAlert(
                id="irregular_cycles",
                severity="advisory",
                category="cycle",
                title="Repeated cycles outside 21–35 days",
                message=(
                    f"{len(outside)} of your last {len(recent_lengths)} cycles ({', '.join(map(str, outside))} days) "
                    "fell outside the typical 21–35 day range. Persistent irregularity can be linked to PCOS, thyroid changes, or stress."
                ),
                recommended_action="Try the PCOS self-check or share your cycle summary with a doctor.",
                source_url=NHS_IRREGULAR_URL,
                source_label="NHS - Irregular periods",
            )
        )

    # 7. Significantly late period (> 7 days past expected window)
    if prediction and prediction.status == "later_than_usual" and (today - prediction.window_end).days >= 4:
        alerts.append(
            ComplicationAlert(
                id="late_period_alert",
                severity="advisory",
                category="late_period",
                title="Period is later than your usual range",
                message=(
                    f"Your period was expected by {prediction.window_end:%d %b}. Occasional late periods are common, "
                    "but if there is any chance of pregnancy, a home pregnancy test is a sensible step."
                ),
                recommended_action="Consider a pregnancy test if relevant, or speak to a doctor if periods remain missed.",
                source_url=NHS_MISSED_URL,
                source_label="NHS - Missed periods",
            )
        )

    # Urgent alerts first
    alerts.sort(key=lambda a: 0 if a.severity == "urgent" else 1)
    return alerts


def build_due_notifications(
    prediction: PeriodPrediction | None,
    fertile_window: FertileWindow | None,
    alerts: list[ComplicationAlert],
    planning_pregnancy: bool,
    today: date | None = None,
    discreet: bool = False,
) -> list[DueNotification]:
    """Compute notifications that are actionable today (period, ovulation/pregnancy planning, complications)."""
    today = today or date.today()
    items: list[DueNotification] = []

    # 1. Complication alerts (highest priority)
    for alert in alerts:
        items.append(
            DueNotification(
                id=f"alert:{alert.id}",
                kind="complication_alert",
                severity=alert.severity,
                title="Health check reminder" if discreet else alert.title,
                body="Open SakhiSahay to review a logged health note." if discreet else f"{alert.message} {alert.recommended_action}",
                action_url="/doctors" if alert.severity == "urgent" else "/tracker",
                action_label="Open Doctor Connect" if alert.severity == "urgent" else "Review in Tracker",
            )
        )

    # 2. Ovulation phase notification for users planning pregnancy
    if planning_pregnancy and fertile_window is not None:
        if fertile_window.status == "active":
            items.append(
                DueNotification(
                    id=f"ovulation:active:{fertile_window.window_start.isoformat()}",
                    kind="ovulation_window",
                    severity="info",
                    title="Cycle reminder" if discreet else "Ovulation window is active",
                    body=(
                        "Open your tracker for today's cycle update."
                        if discreet
                        else (
                            f"Your estimated fertile window is {fertile_window.window_start:%d %b}–{fertile_window.window_end:%d %b} "
                            f"(estimated ovulation around {fertile_window.estimated_ovulation:%d %b}, cycle day {fertile_window.estimated_ovulation_day}). "
                            "Log a positive ovulation (LH) test if you use one to refine your dates."
                        )
                    ),
                    action_url="/tracker",
                    action_label="Log ovulation test / symptoms",
                )
            )
        elif fertile_window.status == "upcoming" and 0 <= fertile_window.days_until_start <= 2:
            when = "today" if fertile_window.days_until_start == 0 else f"in {fertile_window.days_until_start} day(s)"
            items.append(
                DueNotification(
                    id=f"ovulation:upcoming:{fertile_window.window_start.isoformat()}",
                    kind="ovulation_window",
                    severity="info",
                    title="Upcoming cycle reminder" if discreet else f"Fertile window starts {when}",
                    body=(
                        "Open your tracker to review upcoming dates."
                        if discreet
                        else (
                            f"Based on your predicted cycle length, your fertile window begins around cycle day "
                            f"{fertile_window.cycle_day_start} ({fertile_window.window_start:%d %b}). "
                            "If you are planning pregnancy, you can begin tracking ovulation tests now."
                        )
                    ),
                    action_url="/tracker",
                    action_label="View fertile window",
                )
            )

    # 3. Upcoming period notification (0 to 3 days before expected start, or "due")
    if prediction is not None and prediction.status in ("upcoming", "due"):
        if prediction.status == "due" or 0 <= prediction.days_until <= 3:
            if prediction.days_until <= 0:
                title = "Upcoming reminder" if discreet else "Your period could start any day"
            else:
                title = "Upcoming reminder" if discreet else f"Period likely in ~{prediction.days_until} day(s)"
            items.append(
                DueNotification(
                    id=f"period:{prediction.predicted_start.isoformat()}",
                    kind="period_upcoming",
                    severity="info",
                    title=title,
                    body=(
                        "Open SakhiSahay to check your calendar."
                        if discreet
                        else f"Expected window: {prediction.window_start:%d %b} to {prediction.window_end:%d %b}. Keep pads handy and log day 1 when it starts."
                    ),
                    action_url="/tracker",
                    action_label="Open Tracker",
                )
            )

    return items
