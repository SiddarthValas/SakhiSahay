"""PCOS self-check model: logistic regression stored as plain JSON.

Trained on the Kerala PCOS dataset (541 women, 10 hospitals; Kottarathil,
Kaggle). Inputs are only things a woman can answer at home or that the app's
tracker already knows. Lab and ultrasound values are deliberately left out:
they are what a doctor uses to make the diagnosis.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

MODEL_PATH = Path(__file__).with_name("model.json")

# Order matters: it is the model's feature order.
SELF_FEATURES = [
    "age",
    "bmi",
    "irregular_cycles",
    "period_days",
    "weight_gain",
    "hair_growth",
    "skin_darkening",
    "hair_loss",
    "pimples",
    "fast_food",
    "regular_exercise",
]

# With an ultrasound report: total follicle count, both ovaries (optional input).
ULTRASOUND_FEATURES = SELF_FEATURES + ["follicles"]

LABELS = {
    "age": "age",
    "bmi": "BMI",
    "irregular_cycles": "irregular cycles",
    "period_days": "days of bleeding per period",
    "weight_gain": "recent weight gain",
    "hair_growth": "extra facial or body hair",
    "skin_darkening": "dark, velvety skin patches",
    "hair_loss": "hair thinning on the scalp",
    "pimples": "acne",
    "fast_food": "frequent fast food",
    "regular_exercise": "regular exercise",
    "follicles": "20 or more follicles in one ovary on your ultrasound report",
}


@dataclass(frozen=True)
class PcosModel:
    features: list[str]
    mean: list[float]
    scale: list[float]
    coef: list[float]
    intercept: float
    threshold_low: float
    threshold_high: float

    def _z(self, values: dict[str, float]) -> list[float]:
        return [(values[f] - m) / (s or 1.0) for f, m, s in zip(self.features, self.mean, self.scale)]

    def probability(self, values: dict[str, float]) -> float:
        z = self.intercept + sum(w * x for w, x in zip(self.coef, self._z(values)))
        return 1 / (1 + math.exp(-z))

    def zone(self, p: float) -> str:
        if p >= self.threshold_high:
            return "high"
        if p < self.threshold_low:
            return "low"
        return "moderate"

    def contributions(self, values: dict[str, float]) -> list[tuple[str, float]]:
        out = [(f, w * x) for f, w, x in zip(self.features, self.coef, self._z(values))]
        return sorted(out, key=lambda t: -abs(t[1]))


@lru_cache(maxsize=4)
def load_model(path: str | None = None, variant: str = "self") -> PcosModel:
    """variant: "self" (answers only) or "ultrasound" (answers + follicle count from a report)."""
    d = json.loads(Path(path or MODEL_PATH).read_text())
    if variant == "ultrasound":
        d = d["ultrasound"]
    return PcosModel(d["features"], d["mean"], d["scale"], d["coef"], d["intercept"], d["threshold_low"], d["threshold_high"])
