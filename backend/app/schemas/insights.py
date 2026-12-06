from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel

InsightKind = Literal["cycle_length", "period_duration", "symptom_frequency", "symptom_days", "guidance"]


class Insight(BaseModel):
    """A single descriptive statement derived only from stored records.

    `basis` explains exactly which numbers produced the statement so the UI and
    the viva can show how the insight was calculated.
    """

    kind: InsightKind
    title: str
    statement: str
    basis: str
    records_used: int
    source_url: str | None = None
    source_label: str | None = None


class CycleStats(BaseModel):
    logged_periods: int
    completed_cycles: int
    cycle_lengths_days: list[int]
    average_cycle_length: float | None
    median_cycle_length: float | None
    shortest_cycle: int | None
    longest_cycle: int | None
    average_period_duration: float | None
    periods_with_duration: int
    last_period_start: date | None
    days_since_last_period_start: int | None


class DataRequirement(BaseModel):
    """Tells the UI what is still needed before a statistic can be shown."""

    metric: str
    message: str


PredictionStatus = Literal["upcoming", "due", "later_than_usual", "period_now"]


class PeriodPrediction(BaseModel):
    """Next-period estimate from the user's own cycles (hierarchical Bayes model)."""

    predicted_start: date
    window_start: date            # 80% range
    window_end: date
    expected_cycle_length: float
    days_until: int               # negative once the predicted day has passed
    status: PredictionStatus
    cycles_used: int
    cycles_excluded: int          # unusually long or impossible cycles left out
    personal_weight: float        # 0 = typical cycles only, 1 = entirely her own history
    basis: str
    symptom_hint: str | None = None
    # history: from her cycle lengths; ovulation: from a positive ovulation test this cycle;
    # late_update: re-forecast because no period has started by the predicted date.
    method: Literal["history", "ovulation", "late_update"] = "history"


FertileWindowStatus = Literal["upcoming", "active", "passed", "confirmed_lh"]


class FertileWindow(BaseModel):
    """Dynamic ovulation & fertile-window estimate derived from her predicted cycle length and luteal phase."""

    window_start: date
    window_end: date
    estimated_ovulation: date
    cycle_day_start: int
    cycle_day_end: int
    estimated_ovulation_day: int
    status: FertileWindowStatus
    days_until_start: int
    prompt_lh_test: bool
    basis: str
    planning_note: str
    disclaimer: str = "Estimated fertile window for awareness and pregnancy planning only. Do not use as contraception."


AlertSeverity = Literal["advisory", "urgent"]
AlertCategory = Literal["bleeding", "cycle", "pain", "infection", "late_period", "general"]


class ComplicationAlert(BaseModel):
    """Proactive alert derived from logged periods, symptoms, or complications."""

    id: str
    severity: AlertSeverity
    category: AlertCategory
    title: str
    message: str
    recommended_action: str
    source_url: str | None = None
    source_label: str | None = None


class CycleTrendPoint(BaseModel):
    """One completed cycle for dashboard trend visualisation."""

    start_date: date
    length_days: int
    period_days: int | None = None
    normal_range: bool = True


class SymptomTrendPoint(BaseModel):
    """Aggregated symptom count in the last 90 days for dashboard visualisation."""

    symptom: str
    label: str
    group: str
    days: int
    severe_days: int = 0


class InsightsResponse(BaseModel):
    stats: CycleStats
    insights: list[Insight]
    requirements: list[DataRequirement]
    prediction: PeriodPrediction | None = None
    fertile_window: FertileWindow | None = None
    alerts: list[ComplicationAlert] = []
    planning_pregnancy: bool = False
    cycle_trend: list[CycleTrendPoint] = []
    symptom_trend: list[SymptomTrendPoint] = []
    generated_from: str = "Your stored records only. Nothing here is a diagnosis."
