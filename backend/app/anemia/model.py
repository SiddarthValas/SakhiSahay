"""Load the trained logistic-regression model (plain JSON, no scikit-learn at runtime)."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

MODEL_PATH = Path(__file__).with_name("model.json")


@dataclass(frozen=True)
class AnemiaModel:
    features: list[str]
    mean: list[float]
    scale: list[float]
    coef: list[float]
    intercept: float
    threshold_low: float
    threshold_high: float
    trained_on: str
    label: str

    def probability(self, feats: dict[str, float], female: bool) -> float:
        values = {**feats, "sex_female": 1.0 if female else 0.0}
        z = self.intercept
        for name, mu, sd, w in zip(self.features, self.mean, self.scale, self.coef):
            z += w * (values[name] - mu) / (sd or 1.0)
        return 1.0 / (1.0 + math.exp(-z))

    def zone(self, p: float) -> str:
        if p >= self.threshold_high:
            return "likely"
        if p < self.threshold_low:
            return "unlikely"
        return "borderline"

    def contributions(self, feats: dict[str, float], female: bool) -> list[tuple[str, float]]:
        """Per-feature contribution to the log-odds (for the 'why' panel)."""
        values = {**feats, "sex_female": 1.0 if female else 0.0}
        out = [
            (name, w * (values[name] - mu) / (sd or 1.0))
            for name, mu, sd, w in zip(self.features, self.mean, self.scale, self.coef)
        ]
        return sorted(out, key=lambda t: -abs(t[1]))


@lru_cache(maxsize=1)
def load_model(path: str | None = None) -> AnemiaModel:
    data = json.loads(Path(path or MODEL_PATH).read_text())
    return AnemiaModel(
        features=data["features"],
        mean=data["mean"],
        scale=data["scale"],
        coef=data["coef"],
        intercept=data["intercept"],
        threshold_low=data["threshold_low"],
        threshold_high=data["threshold_high"],
        trained_on=data["trained_on"],
        label=data["label"],
    )
