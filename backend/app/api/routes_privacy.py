"""Privacy centre: what is stored, export everything, erase everything.

Designed to support the data principal's rights in India's Digital Personal
Data Protection Act, 2023: access to information about her personal data
(section 11) and correction and erasure (section 12). Correction is already
possible record by record in the tracker.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import delete, func, select

from app.api.deps import CurrentUser, DbSession
from app.db import models

router = APIRouter(prefix="/api/privacy", tags=["privacy"])

NEVER_STORED = [
    "Assistant questions and answers in SakhiSahay (live requests go to the configured model provider)",
    "Earlier chat messages sent for conversation safety",
    "User photos or uploaded images (never stored)",
    "Your PCOS self-check answers (only the result band, if you choose to save it)",
    "Visit summaries (made when you ask, never kept)",
]

STORED = {
    "periods": (models.PeriodRecord, "Period start and end dates, flow and your notes"),
    "symptoms": (models.SymptomRecord, "Symptoms you logged, with severity and notes"),
    "anemia_screens": (models.AnemiaScreen, "Previously saved eye-check results (score and advice level)"),
    "pcos_checks": (models.PcosCheck, "PCOS self-check results you chose to save (model score and band)"),
}


class StoredItem(BaseModel):
    key: str
    what: str
    count: int


class PrivacySummary(BaseModel):
    stored: list[StoredItem]
    never_stored: list[str]
    rights_note: str = (
        "You can see, export and erase everything here at any time. Designed to support your rights to access (section 11) "
        "and correction and erasure (section 12) under India's Digital Personal Data Protection Act, 2023."
    )


@router.get("/summary", response_model=PrivacySummary)
def summary(db: DbSession, user: CurrentUser) -> PrivacySummary:
    items = []
    for key, (model, what) in STORED.items():
        n = db.scalar(select(func.count()).select_from(model).where(model.user_id == user.id)) or 0
        items.append(StoredItem(key=key, what=what, count=n))
    return PrivacySummary(stored=items, never_stored=NEVER_STORED)


def _rows(db, model, user_id: str) -> list[dict]:
    cols = [c.key for c in model.__table__.columns if c.key != "user_id"]
    out = []
    for r in db.scalars(select(model).where(model.user_id == user_id)).all():
        out.append({c: (v.isoformat() if hasattr(v, "isoformat") else v) for c in cols for v in [getattr(r, c)]})
    return out


@router.get("/export")
def export(db: DbSession, user: CurrentUser) -> dict:
    """Everything stored about the current user, as JSON she can download."""
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "app": "SakhiSahay",
        "profile": {"display_name": user.display_name, "preferred_language": user.preferred_language},
        **{key: _rows(db, model, user.id) for key, (model, _) in STORED.items()},
        "never_stored": NEVER_STORED,
    }


@router.delete("/all")
def erase_all(db: DbSession, user: CurrentUser) -> dict[str, int]:
    """Erase every record belonging to the current user, in one go."""
    counts = {}
    for key, (model, _) in STORED.items():
        counts[key] = db.execute(delete(model).where(model.user_id == user.id)).rowcount or 0
    db.execute(delete(models.PushSubscription).where(models.PushSubscription.user_id == user.id))
    user.planning_pregnancy = False
    db.commit()
    return counts
