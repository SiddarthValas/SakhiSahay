from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.db import models
from app.schemas.summary import SummaryRequest, VisitSummary
from app.services import tracker_service
from app.services.visit_summary import build_summary

router = APIRouter(prefix="/api/summary", tags=["visit-summary"])


@router.post("", response_model=VisitSummary)
def visit_summary(req: SummaryRequest, db: DbSession, user: CurrentUser) -> VisitSummary:
    """Built on demand from the user's own records; nothing about it is stored."""
    anemia = db.scalars(select(models.AnemiaScreen).where(models.AnemiaScreen.user_id == user.id)).all()
    pcos = db.scalars(select(models.PcosCheck).where(models.PcosCheck.user_id == user.id)).all()
    return build_summary(
        req,
        tracker_service.list_periods(db, user.id),
        tracker_service.list_symptoms(db, user.id),
        list(anemia),
        list(pcos),
    )
