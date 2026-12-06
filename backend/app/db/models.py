from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """An individual user account (or a preserved legacy account)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(256), nullable=True)
    display_name: Mapped[str] = mapped_column(String(80), default="Friend")
    preferred_language: Mapped[str] = mapped_column(String(12), default="en")
    # Consent flag for the (future) personalised-assistant feature. Defaults to off.
    consent_personalisation: Mapped[bool] = mapped_column(Boolean, default=False)
    # Opt-in flag for pregnancy planning: enables dynamic ovulation / fertile-window prompts & reminders.
    planning_pregnancy: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    periods: Mapped[list["PeriodRecord"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    symptoms: Mapped[list["SymptomRecord"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    anemia_screens: Mapped[list["AnemiaScreen"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    pcos_checks: Mapped[list["PcosCheck"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    push_subscriptions: Mapped[list["PushSubscription"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )


class AccessKey(Base):
    __tablename__ = "account_access_keys"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    digest: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)


class AccountSession(Base):
    __tablename__ = "account_sessions"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    access_key_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[int] = mapped_column(Integer, index=True, nullable=False)


class PasswordResetToken(Base):
    """Single-use, 15-minute password reset token (stored as SHA-256 digest only)."""

    __tablename__ = "password_reset_tokens"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    expires_at: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class PeriodRecord(Base):
    __tablename__ = "period_records"
    __table_args__ = (Index("ix_period_user_start", "user_id", "start_date"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # light | medium | heavy | spotting  (optional; users are never forced to record flow)
    flow: Mapped[str | None] = mapped_column(String(16), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="periods")


class SymptomRecord(Base):
    __tablename__ = "symptom_records"
    __table_args__ = (Index("ix_symptom_user_date", "user_id", "record_date"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    record_date: Mapped[date] = mapped_column(Date, nullable=False)
    symptom: Mapped[str] = mapped_column(String(40), nullable=False)
    # 1 (mild) .. 3 (severe); optional because not every symptom has a meaningful severity
    severity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="symptoms")


class AnemiaScreen(Base):
    """Result of one eyelid-photo screen. The photo itself is never stored."""

    __tablename__ = "anemia_screens"
    __table_args__ = (Index("ix_anemia_user_created", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    probability: Mapped[float] = mapped_column(Float, nullable=False)
    photo_zone: Mapped[str] = mapped_column(String(16), nullable=False)    # unlikely | borderline | likely
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)       # no_clear_signs | consider_test | get_tested
    tracker_factors: Mapped[str | None] = mapped_column(Text, nullable=True)  # comma-separated keys
    model_version: Mapped[int] = mapped_column(Integer, default=1)

    user: Mapped[User] = relationship(back_populates="anemia_screens")


class PcosCheck(Base):
    """Result of one PCOS self-check. The individual answers are not stored."""

    __tablename__ = "pcos_checks"
    __table_args__ = (Index("ix_pcos_user_created", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    probability: Mapped[float] = mapped_column(Float, nullable=False)
    zone: Mapped[str] = mapped_column(String(12), nullable=False)    # low | moderate | high
    model_version: Mapped[int] = mapped_column(Integer, default=1)

    user: Mapped[User] = relationship(back_populates="pcos_checks")


class KnowledgeSource(Base):
    """Registry of ingested knowledge sources (mirrors the YAML manifest after ingestion).

    Chunks themselves live in Qdrant; this table lets the API expose what the
    assistant can cite and records extraction outcomes for auditability.
    """

    __tablename__ = "knowledge_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    publisher: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(40), nullable=False)
    topic: Mapped[str] = mapped_column(String(60), nullable=False)
    language: Mapped[str] = mapped_column(String(12), default="en")
    published_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    updated_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    accessed_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    license_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # indexed | failed | pending
    status_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    ingested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PushSubscription(Base):
    """Web Push subscription and notification preferences for a user."""

    __tablename__ = "push_subscriptions"
    __table_args__ = (Index("ix_push_user", "user_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    endpoint: Mapped[str] = mapped_column(Text, nullable=False)
    p256dh: Mapped[str] = mapped_column(String(256), nullable=False)
    auth: Mapped[str] = mapped_column(String(128), nullable=False)
    notify_period: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_ovulation: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_complications: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="push_subscriptions")
