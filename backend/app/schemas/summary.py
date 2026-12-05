from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.insights import PeriodPrediction


class SummaryRequest(BaseModel):
    months: int = Field(6, ge=1, le=24)
    include_cycles: bool = True
    include_symptoms: bool = True
    include_mood_symptoms: bool = True
    include_checks: bool = True
    reason: str | None = Field(None, max_length=500)
    questions: list[str] = Field(default_factory=list, max_length=10)


class PeriodRow(BaseModel):
    start: date
    end: date | None
    days: int | None
    flow: str | None
    cycle_length: int | None   # days from this start to the next start


class CycleSection(BaseModel):
    periods_logged: int
    last_period_start: date | None
    median_cycle_length: float | None
    shortest_cycle: int | None
    longest_cycle: int | None
    cycles_outside_21_35: int
    average_period_days: float | None
    longest_period_days: int | None
    heavy_flow_periods: int
    periods: list[PeriodRow]
    prediction: PeriodPrediction | None


class SymptomRow(BaseModel):
    symptom: str
    days: int
    max_severity: int | None


class CheckRow(BaseModel):
    check: str
    date: date
    result: str


class Flag(BaseModel):
    text: str
    basis: str


class VisitSummary(BaseModel):
    generated_on: date
    covers_from: date
    covers_to: date
    reason: str | None
    questions: list[str]
    suggested_specialist: Literal["gynecologist", "general-physician"]
    specialist_reason: str
    flags: list[Flag]
    cycles: CycleSection | None
    symptoms: list[SymptomRow] | None
    checks: list[CheckRow] | None
    note: str = (
        "Prepared by the user with SakhiSahay from her own records. Self-tracked data and screening results, "
        "not a diagnosis. Any saved eye-check score is a historical research result. The exploratory PCOS "
        "self-check was trained on a Kerala hospital dataset."
    )
