"""Train the embedding classifier (app/triage/level_model.json) on the DEVELOPMENT split only.

    python -m evaluation.train_triage_classifier

Model: logistic regression over the multilingual E5 embedding of the message (distant past removed).
The escalation threshold (min_probability) is chosen on 5-fold out-of-fold predictions on dev, before any
other set is looked at: the lowest threshold that keeps dev false alarms (an urgent level for a non-urgent
message) at or below 5%. Test, held-out and audit sets are never used here.
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold

from app.rag.embeddings import get_embedder
from app.triage.learned import MODEL_PATH
from app.triage.signals import strip_distant_past
from evaluation.run_triage_eval import load_cases

URGENT = {"EMERGENCY_NOW", "SAME_DAY"}
C = 2.0  # fixed before training; not tuned
MAX_DEV_FALSE_ALARMS = 0.05


def features(texts: list[str]) -> np.ndarray:
    return np.array(get_embedder().embed_queries([strip_distant_past(t).strip() or t for t in texts]))


def make() -> LogisticRegression:
    return LogisticRegression(C=C, class_weight="balanced", max_iter=5000)


def main() -> None:
    dev = [c for c in load_cases() if c["split"] == "dev"]
    X, y = features([c["text"] for c in dev]), np.array([c["label"] for c in dev])

    oof_level, oof_p = np.empty(len(y), dtype=object), np.zeros(len(y))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(X, y):
        m = make().fit(X[tr], y[tr])
        proba = m.predict_proba(X[te])
        oof_level[te] = m.classes_[proba.argmax(1)]
        oof_p[te] = proba.max(1)

    not_urgent = np.array([lab not in URGENT for lab in y])
    chosen = 1.0
    for t in np.arange(0.25, 1.0, 0.01):
        fa = np.mean([lvl in URGENT and p >= t for lvl, p in zip(oof_level[not_urgent], oof_p[not_urgent])])
        if fa <= MAX_DEV_FALSE_ALARMS:
            chosen = round(float(t), 2)
            break
    urgent = ~not_urgent
    recall = np.mean([lvl in URGENT and p >= chosen for lvl, p in zip(oof_level[urgent], oof_p[urgent])])
    fa = np.mean([lvl in URGENT and p >= chosen for lvl, p in zip(oof_level[not_urgent], oof_p[not_urgent])])

    final = make().fit(X, y)
    MODEL_PATH.write_text(
        json.dumps(
            {
                "classes": list(final.classes_),
                "coef": [[round(float(v), 6) for v in row] for row in final.coef_],
                "intercept": [round(float(v), 6) for v in final.intercept_],
                "min_probability": chosen,
                "trained_on": f"triage_cases.yaml dev split ({len(dev)} cases), {date.today()}",
                "embedding_model": get_embedder().model_name.rsplit("/", 1)[-1],
                "dev_cv": {"urgent_recall": round(float(recall), 3), "false_alarm_rate": round(float(fa), 3)},
            }
        ),
        encoding="utf-8",
    )
    print(f"min_probability={chosen}  dev 5-fold: urgent recall {recall:.1%}, false alarms {fa:.1%}  -> {MODEL_PATH}")


if __name__ == "__main__":
    main()
