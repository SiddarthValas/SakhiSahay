from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, status

from app.api.deps import DbSession, OptionalCurrentUser
from app.rag.pipeline import KnowledgeIndexUnavailable, answer_question
from app.rag.translator import translate_answer_text
from app.schemas.chat import ChatRequest, ChatResponse, TranslateRequest, TranslateResponse
from app.services import tracker_service
from app.services.insights_service import compute_stats
from app.services.triage_context import build_triage_context
from app.triage import TriageContext
from app.knowledge.further_reading import readings_for
from app.schemas.chat import FurtherReadingOut

router = APIRouter(prefix="/api/chat", tags=["assistant"])
log = logging.getLogger("sakhisahay.chat")


def _tracker_context(db: DbSession, user_id: str) -> str | None:
    """Numeric-only summary of the user's own records. Free-text notes are never included."""
    periods = tracker_service.list_periods(db, user_id)
    if not periods:
        return None
    stats = compute_stats(periods)
    lines = [f"- Logged periods: {stats.logged_periods}"]
    if stats.cycle_lengths_days:
        lines.append(
            f"- Recorded cycle lengths (days between period starts): {', '.join(map(str, stats.cycle_lengths_days))}"
        )
    if stats.average_period_duration is not None:
        lines.append(f"- Average recorded period duration: {stats.average_period_duration:g} days")
    if stats.days_since_last_period_start is not None:
        lines.append(f"- Days since last recorded period start: {stats.days_since_last_period_start}")
    symptoms = tracker_service.list_symptoms(db, user_id)
    if symptoms:
        counts: dict[str, int] = {}
        for s in symptoms:
            counts[s.symptom] = counts.get(s.symptom, 0) + 1
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:4]
        lines.append("- Most logged symptoms: " + ", ".join(f"{k} ({v} entries)" for k, v in top))
    return "\n".join(lines)


@router.post("", response_model=ChatResponse)
def chat(payload: ChatRequest, db: DbSession, user: OptionalCurrentUser) -> ChatResponse:
    """Answer a women's-health question with retrieved, cited evidence.

    Anonymous visitors (user is None) can ask questions freely; tracker records
    are only read when an authenticated user is signed in and not in anonymous mode.
    """
    can_read_tracker = user is not None and not payload.anonymous
    context = _tracker_context(db, user.id) if payload.include_tracker_context and can_read_tracker else None
    if payload.use_tracker_for_safety and can_read_tracker:
        triage_context = build_triage_context(db, user.id, payload.life_stage)
    else:
        triage_context = TriageContext(
            pregnant=True if payload.life_stage == "pregnant" else (False if payload.life_stage == "not_pregnant" else None),
            postpartum=payload.life_stage == "postpartum",
        )
    try:
        response = answer_question(
            payload.question,
            payload.language,
            tracker_context=context,
            triage_context=triage_context,
            history=payload.history,
            allow_live_model=payload.allow_live_model,
            issued=(payload.issued_triage.level, payload.issued_triage.category) if payload.issued_triage else None,
        )
    except KnowledgeIndexUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    except Exception:  # noqa: BLE001
        # Never leak internals (or the question) into logs or the response.
        log.exception("chat pipeline failure")
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "The assistant hit an unexpected error. Please try again.")
    cited = {s.source_id for s in response.sources}
    response.further_reading = [FurtherReadingOut(**r) for r in readings_for(
        payload.question, response.mode, response.triage.level if response.triage else None) if r["id"] not in cited]
    # Only counts and timings are logged; never the question or answer text.
    triage_level = response.triage.level if response.triage else "-"
    log.info("chat ok mode=%s triage=%s lang=%s sources=%d ms=%d", response.mode, triage_level, response.language_used, len(response.sources), response.latency_ms)
    return response


@router.post("/translate", response_model=TranslateResponse)
def translate_answer(payload: TranslateRequest, _: OptionalCurrentUser) -> TranslateResponse:
    """Seamlessly switch an existing assistant answer between English, Hinglish, and Hindi."""
    translated, model, fallback = translate_answer_text(
        payload.text,
        payload.target_language,
        allow_live_model=payload.allow_live_model,
    )
    return TranslateResponse(
        translated_text=translated,
        target_language=payload.target_language,
        model=model,
        fallback_reason=fallback,
    )
