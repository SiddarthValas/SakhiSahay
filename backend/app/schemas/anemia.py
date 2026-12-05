from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

PhotoZone = Literal["unlikely", "borderline", "likely"]
Outcome = Literal["no_clear_signs", "consider_test", "get_tested"]
DemoSample = Literal["redder", "paler"]


class PhotoFactorOut(BaseModel):
    feature: str
    contribution: float


class AnemiaDemoResponse(BaseModel):
    sample: DemoSample
    photo_zone: PhotoZone
    probability: float
    photo_factors: list[PhotoFactorOut]


class AnemiaScreenOut(BaseModel):
    id: str
    created_at: datetime
    probability: float
    photo_zone: PhotoZone
    outcome: Outcome
    tracker_factors: list[str]
