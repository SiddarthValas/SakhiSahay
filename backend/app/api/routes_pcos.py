from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import delete, select

from app.api.deps import CurrentUser, DbSession, OptionalCurrentUser
from app.db import models
from app.pcos.screen import ULTRASOUND_NOT_USED, Derived, NotScorable, advice, derive_from_tracker, score
from app.schemas.pcos import PcosCheckOut, PcosCheckRequest, PcosCheckResponse, TrackerPrefill
from app.services import tracker_service

router = APIRouter(prefix="/api/pcos", tags=["pcos"])

NOT_SCORABLE = {
    "under_18": "PCOS signs in teenagers are judged differently, so this check is for women 18 and over. Please talk to a doctor.",
    "missing_cycle_info": "Please answer whether your cycles are irregular and how many days your period lasts (or log a few more periods).",
}


@router.get("/prefill", response_model=TrackerPrefill)
def prefill(db: DbSession, user: CurrentUser) -> TrackerPrefill:
    d = derive_from_tracker(tracker_service.list_periods(db, user.id))
    return TrackerPrefill(**d.__dict__)


@router.post("/check", response_model=PcosCheckResponse)
def check(req: PcosCheckRequest, db: DbSession, user: OptionalCurrentUser) -> PcosCheckResponse:
    if user is None and (req.save_result or req.use_tracker):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in to use your tracker or save check results.")
    derived = derive_from_tracker(tracker_service.list_periods(db, user.id)) if (req.use_tracker and user is not None) else Derived()
    try:
        r = score(req.model_dump(), derived)
    except NotScorable as e:
        raise HTTPException(422, {"code": str(e), "message": NOT_SCORABLE[str(e)]}) from e
    saved_id = None
    if req.save_result and user is not None:
        rec = models.PcosCheck(user_id=user.id, probability=r.probability, zone=r.zone)
        db.add(rec)
        db.commit()
        saved_id = rec.id
    return PcosCheckResponse(
        zone=r.zone,
        probability=round(r.probability, 3),
        bmi=r.bmi,
        reasons=r.reasons,
        filled_from_tracker=r.filled_from_tracker,
        advice=advice(r.zone, req.language),
        saved_id=saved_id,
        model_note=(
            "Screening model trained on 541 women from 10 hospitals in Kerala"
            + (", using your answers and the follicle count from your ultrasound report" if r.used_ultrasound else "")
            + ". Not a diagnosis."
        ),
        used_ultrasound=r.used_ultrasound,
        ultrasound_note=ULTRASOUND_NOT_USED[req.language] if r.ultrasound_skipped else None,
    )


@router.get("/history", response_model=list[PcosCheckOut])
def history(db: DbSession, user: CurrentUser) -> list[PcosCheckOut]:
    rows = db.scalars(
        select(models.PcosCheck).where(models.PcosCheck.user_id == user.id).order_by(models.PcosCheck.created_at.desc())
    ).all()
    return [PcosCheckOut(id=r.id, created_at=r.created_at, zone=r.zone, probability=r.probability) for r in rows]


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(db: DbSession, user: CurrentUser) -> Response:
    db.execute(delete(models.PcosCheck).where(models.PcosCheck.user_id == user.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
