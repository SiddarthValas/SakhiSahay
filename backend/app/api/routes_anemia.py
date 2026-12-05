from __future__ import annotations

import base64
import io

from fastapi import APIRouter, HTTPException, Response, status
from PIL import Image, ImageDraw
from sqlalchemy import delete, select

from app.anemia.screen import screen_photo
from app.api.deps import CurrentUser, DbSession
from app.db import models
from app.schemas.anemia import (
    AnemiaDemoResponse,
    AnemiaScreenOut,
    DemoSample,
    PhotoFactorOut,
)
router = APIRouter(prefix="/api/anemia", tags=["anemia"])

FEATURE_LABELS = {
    "a_mean": "redness (a*) of the inner eyelid",
    "a_median": "typical redness (a*)",
    "a_p25": "redness of the palest parts",
    "a_p75": "redness of the reddest parts",
    "L_mean": "brightness",
    "b_mean": "yellow-blue tone (b*)",
    "ei_mean": "erythema index (red vs green)",
    "r_norm_mean": "share of red in the colour",
    "g_norm_mean": "share of green in the colour",
    "red_hue_frac": "share of strongly red pixels",
    "sat_mean": "colour saturation",
    "a_entropy": "unevenness of redness",
    "sex_female": "sex (threshold differs for women and men)",
}


@router.post("/screen", status_code=status.HTTP_410_GONE)
def screen() -> None:
    raise HTTPException(status.HTTP_410_GONE, "Personal photo uploads are closed. The eye-check demo uses built-in samples.")


@router.get("/demo/{sample}", response_model=AnemiaDemoResponse)
def demo(sample: DemoSample) -> AnemiaDemoResponse:
    """Score a predefined synthetic colour crop through the research pipeline."""
    swatch = (190, 70, 80) if sample == "redder" else (215, 170, 165)
    image = Image.new("RGB", (400, 300), (235, 225, 220))
    ImageDraw.Draw(image).ellipse((32, 126, 368, 234), fill=swatch)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    photo = screen_photo(base64.b64encode(buffer.getvalue()).decode("ascii"), (0, 0, 1, 1))
    return AnemiaDemoResponse(
        sample=sample,
        photo_zone=photo.zone,
        probability=round(photo.probability, 3),
        photo_factors=[
            PhotoFactorOut(feature=FEATURE_LABELS.get(n, n), contribution=round(c, 2)) for n, c in photo.top_factors
        ],
    )


@router.get("/history", response_model=list[AnemiaScreenOut])
def history(db: DbSession, user: CurrentUser) -> list[AnemiaScreenOut]:
    rows = db.scalars(
        select(models.AnemiaScreen)
        .where(models.AnemiaScreen.user_id == user.id)
        .order_by(models.AnemiaScreen.created_at.desc())
    ).all()
    return [
        AnemiaScreenOut(
            id=r.id,
            created_at=r.created_at,
            probability=r.probability,
            photo_zone=r.photo_zone,
            outcome=r.outcome,
            tracker_factors=r.tracker_factors.split(",") if r.tracker_factors else [],
        )
        for r in rows
    ]


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(db: DbSession, user: CurrentUser) -> Response:
    db.execute(delete(models.AnemiaScreen).where(models.AnemiaScreen.user_id == user.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
