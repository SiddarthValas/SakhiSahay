"""Notification preferences, Web Push subscriptions, and due alerts (period, ovulation, complications)."""
from __future__ import annotations

import os
from datetime import date

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from app.api.deps import CurrentUser, DbSession
from app.cycles.forecast import build_fertile_window, build_prediction
from app.db import models
from app.services import tracker_service
from app.services.alerts_service import DueNotification, build_due_notifications, evaluate_complication_alerts

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class NotificationPreferences(BaseModel):
    planning_pregnancy: bool = False
    notify_period: bool = True
    notify_ovulation: bool = True
    notify_complications: bool = True
    push_subscribed: bool = False


class NotificationPreferencesUpdate(BaseModel):
    planning_pregnancy: bool | None = None
    notify_period: bool | None = None
    notify_ovulation: bool | None = None
    notify_complications: bool | None = None


class PushSubscriptionIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)
    p256dh: str = Field(min_length=10, max_length=256)
    auth: str = Field(min_length=8, max_length=128)
    notify_period: bool = True
    notify_ovulation: bool = True
    notify_complications: bool = True


class DueNotificationsResponse(BaseModel):
    generated_on: date
    planning_pregnancy: bool
    notifications: list[DueNotification]


@router.get("/vapid-public-key")
def vapid_public_key() -> dict[str, str | None]:
    """Return the configured Web Push VAPID public key, or None if not configured on this server."""
    key = os.environ.get("VAPID_PUBLIC_KEY", "").strip() or None
    return {"public_key": key}


@router.get("/preferences", response_model=NotificationPreferences)
def get_preferences(db: DbSession, user: CurrentUser) -> NotificationPreferences:
    sub = db.scalar(
        select(models.PushSubscription)
        .where(models.PushSubscription.user_id == user.id)
        .order_by(models.PushSubscription.updated_at.desc())
    )
    return NotificationPreferences(
        planning_pregnancy=bool(user.planning_pregnancy),
        notify_period=bool(sub.notify_period) if sub else True,
        notify_ovulation=bool(sub.notify_ovulation) if sub else True,
        notify_complications=bool(sub.notify_complications) if sub else True,
        push_subscribed=sub is not None,
    )


@router.put("/preferences", response_model=NotificationPreferences)
def update_preferences(payload: NotificationPreferencesUpdate, db: DbSession, user: CurrentUser) -> NotificationPreferences:
    if payload.planning_pregnancy is not None:
        user.planning_pregnancy = payload.planning_pregnancy
    subs = list(db.scalars(select(models.PushSubscription).where(models.PushSubscription.user_id == user.id)))
    for sub in subs:
        if payload.notify_period is not None:
            sub.notify_period = payload.notify_period
        if payload.notify_ovulation is not None:
            sub.notify_ovulation = payload.notify_ovulation
        if payload.notify_complications is not None:
            sub.notify_complications = payload.notify_complications
    db.commit()
    db.refresh(user)
    return get_preferences(db, user)


@router.post("/subscribe", response_model=NotificationPreferences, status_code=status.HTTP_201_CREATED)
def subscribe_push(payload: PushSubscriptionIn, db: DbSession, user: CurrentUser) -> NotificationPreferences:
    existing = db.scalar(
        select(models.PushSubscription).where(
            models.PushSubscription.user_id == user.id,
            models.PushSubscription.endpoint == payload.endpoint,
        )
    )
    if existing is None:
        db.add(
            models.PushSubscription(
                user_id=user.id,
                endpoint=payload.endpoint,
                p256dh=payload.p256dh,
                auth=payload.auth,
                notify_period=payload.notify_period,
                notify_ovulation=payload.notify_ovulation,
                notify_complications=payload.notify_complications,
            )
        )
    else:
        existing.p256dh = payload.p256dh
        existing.auth = payload.auth
        existing.notify_period = payload.notify_period
        existing.notify_ovulation = payload.notify_ovulation
        existing.notify_complications = payload.notify_complications
    db.commit()
    return get_preferences(db, user)


@router.delete("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe_push(db: DbSession, user: CurrentUser) -> Response:
    db.execute(delete(models.PushSubscription).where(models.PushSubscription.user_id == user.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/due", response_model=DueNotificationsResponse)
def get_due_notifications(
    db: DbSession,
    user: CurrentUser,
    discreet: bool = False,
) -> DueNotificationsResponse:
    """Return actionable notifications today: upcoming period, ovulation phase (if planning pregnancy), and complication alerts."""
    today = date.today()
    periods = tracker_service.list_periods(db, user.id)
    symptoms = tracker_service.list_symptoms(db, user.id)
    prediction = build_prediction(periods, symptoms, today)
    fertile_window = build_fertile_window(periods, symptoms, prediction, today)
    alerts = evaluate_complication_alerts(periods, symptoms, prediction, today)
    items = build_due_notifications(
        prediction=prediction,
        fertile_window=fertile_window,
        alerts=alerts,
        planning_pregnancy=bool(user.planning_pregnancy),
        today=today,
        discreet=discreet,
    )
    return DueNotificationsResponse(
        generated_on=today,
        planning_pregnancy=bool(user.planning_pregnancy),
        notifications=items,
    )
