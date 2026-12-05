from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Zone = Literal["low", "moderate", "high"]


class PcosCheckRequest(BaseModel):
    age: int = Field(..., ge=10, le=60)
    height_cm: float = Field(..., ge=120, le=210)
    weight_kg: float = Field(..., ge=25, le=200)
    # Used only when the tracker cannot answer (fewer than 2 cycles / 2 periods with end dates logged).
    irregular_cycles: bool | None = None
    period_days: float | None = Field(None, ge=0, le=15)
    weight_gain: bool
    hair_growth: bool
    skin_darkening: bool
    hair_loss: bool
    pimples: bool
    fast_food: bool
    regular_exercise: bool
    # Optional, from an ultrasound report: number of follicles in each ovary. Both or neither.
    follicles_left: int | None = Field(None, ge=0, le=60)
    follicles_right: int | None = Field(None, ge=0, le=60)
    # Optional. Within 8 years of the first period, ultrasound counts are not used (2023 guideline).
    years_since_first_period: int | None = Field(None, ge=0, le=45)
    use_tracker: bool = True
    save_result: bool = False
    language: Literal["en", "hi", "hinglish"] = "en"

    @model_validator(mode="after")
    def _both_ovaries(self) -> "PcosCheckRequest":
        if (self.follicles_left is None) != (self.follicles_right is None):
            raise ValueError("Enter the follicle count for both ovaries, or leave both empty.")
        return self


class PcosCheckResponse(BaseModel):
    zone: Zone
    probability: float
    bmi: float
    reasons: list[str]
    filled_from_tracker: list[str]
    advice: list[str]
    saved_id: str | None = None
    model_note: str
    used_ultrasound: bool = False
    ultrasound_note: str | None = None


class PcosCheckOut(BaseModel):
    id: str
    created_at: datetime
    zone: Zone
    probability: float


class TrackerPrefill(BaseModel):
    irregular_cycles: bool | None
    irregular_evidence: str | None
    period_days: float | None
    period_evidence: str | None
