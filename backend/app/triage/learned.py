"""Embedding classifier for the urgency level: logistic regression over the multilingual E5 embedding.

Trained offline on the development cases only (evaluation/train_triage_classifier.py) and stored as plain
JSON weights, so it runs on the embedding model the app already loads: no network and a few milliseconds.
It is a second opinion: it can raise the level the rules give, never lower it.
"""
from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

log = logging.getLogger("sakhisahay.triage.learned")
MODEL_PATH = Path(__file__).with_name("level_model.json")


@dataclass
class LevelPrediction:
    level: str
    probability: float


class LevelModel:
    def __init__(self, data: dict) -> None:
        self.classes: list[str] = data["classes"]
        self.coef: list[list[float]] = data["coef"]
        self.intercept: list[float] = data["intercept"]
        self.min_probability: float = data.get("min_probability", 0.0)
        self.trained_on: str = data.get("trained_on", "")

    def predict(self, text: str) -> LevelPrediction:
        from app.rag.embeddings import get_embedder

        x = get_embedder().embed_query(text)
        scores = [sum(w * v for w, v in zip(row, x)) + b for row, b in zip(self.coef, self.intercept)]
        top = max(scores)
        exps = [math.exp(s - top) for s in scores]
        total = sum(exps)
        i = max(range(len(scores)), key=scores.__getitem__)
        return LevelPrediction(self.classes[i], exps[i] / total)


@lru_cache
def get_level_model() -> LevelModel | None:
    if not MODEL_PATH.exists():
        return None
    try:
        return LevelModel(json.loads(MODEL_PATH.read_text(encoding="utf-8")))
    except Exception as exc:  # noqa: BLE001
        log.warning("level model unreadable (%s)", type(exc).__name__)
        return None
