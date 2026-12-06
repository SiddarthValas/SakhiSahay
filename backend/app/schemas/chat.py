from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.rag.language import Language, LanguageChoice

ResponseMode = Literal["llm", "retrieval_only", "insufficient_evidence", "triage_template", "curated_guidance"]
TriageLevel = Literal["ROUTINE", "SEE_DOCTOR", "SAME_DAY", "EMERGENCY_NOW"]
LifeStage = Literal["pregnant", "postpartum", "not_pregnant"]


class IssuedTriage(BaseModel):
    """The most recent urgent decision the app already showed in this chat (sent back by the browser).

    It can only raise urgency, never lower it, so a wrong or tampered value can only make the reply more
    cautious. It lets an earlier warning survive when the user switches Live AI off mid-chat, without
    sending anything to a model."""

    level: Literal["SAME_DAY", "EMERGENCY_NOW"]
    category: str | None = Field(default=None, max_length=60)


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    language: LanguageChoice = "auto"
    allow_live_model: bool = True
    # Explicit, per-request consent to include a numeric summary of the user's own
    # tracker records (no notes). Off by default.
    include_tracker_context: bool = False
    # Optional, user-declared. Makes triage stage-aware (e.g. bleeding while pregnant).
    life_stage: LifeStage | None = None
    # Let the server-side safety check read the user's own tracker (late period, symptoms logged
    # today/yesterday). Stays on the server; never sent to the language model.
    use_tracker_for_safety: bool = True
    # Relevant earlier messages retained for this chat (oldest first, at most 6). Sent by the browser,
    # used only to keep urgent advice consistent across turns, never stored.
    history: list[Annotated[str, Field(max_length=1000)]] = Field(default_factory=list, max_length=6)
    # Anonymous Ask: the server reads none of her records for this question (no tracker,
    # no profile), whatever the other flags say. Life stage, if given, is used for this answer only.
    anonymous: bool = False
    issued_triage: IssuedTriage | None = None


class SourceRef(BaseModel):
    ref: int
    chunk_id: str | None = None
    source_id: str
    title: str
    publisher: str
    url: str
    doc_type: str
    topic: str
    section: str | None
    excerpt: str
    score: float | None
    accessed_date: str | None
    updated_date: str | None
    cited: bool


class SafetyNoticeOut(BaseModel):
    level: Literal["advisory", "urgent"]
    title: str
    message: str
    source_url: str | None = None
    source_label: str | None = None


class SafetyOut(BaseModel):
    level: Literal["none", "advisory", "urgent"]
    notices: list[SafetyNoticeOut]


class TriageSignalOut(BaseModel):
    signal: str
    source: Literal["text", "semantic", "context", "conversation", "learned", "llm"]
    evidence: str


class TriageOut(BaseModel):
    """Why the safety layer decided what it did - shown to the user as "why this decision"."""

    level: TriageLevel
    category: str | None
    title: str | None
    signals: list[TriageSignalOut]
    source_url: str | None = None
    source_label: str | None = None
    # Set when the post-generation check found urgent advice in the model's answer.
    post_check: str | None = None
    # Conversation safety: the level comes from an earlier message in this chat.
    safety_history: list[str] = Field(default_factory=list)
    carried_from_earlier: bool = False
    barriers: list[str] = Field(default_factory=list)
    symptom_eased: bool = False


class FurtherReadingOut(BaseModel):
    """An Indian guideline on the question's topic, linked for the reader when the answer does not already cite it."""

    id: str
    title: str
    publisher: str
    url: str
    topic: str
    why: str
    terms: str


class ChatResponse(BaseModel):
    answer: str
    mode: ResponseMode
    language_detected: Language
    language_used: Language
    sources: list[SourceRef]
    safety: SafetyOut
    model: str | None
    retrieved_count: int
    best_score: float | None
    evidence_strength: Literal["none", "weak", "moderate", "strong"]
    latency_ms: int
    fallback_reason: str | None = None
    fallback_code: Literal["model_disabled", "rate_limited", "provider_unavailable", "invalid_references", "foreign_contact"] | None = None
    retry_after_seconds: float | None = None
    tracker_context_used: bool = False
    triage: TriageOut | None = None
    disclaimer: str
    further_reading: list[FurtherReadingOut] = Field(default_factory=list)


class TranslateRequest(BaseModel):
    text: str = Field(min_length=2, max_length=6000)
    target_language: Language
    allow_live_model: bool = True


class TranslateResponse(BaseModel):
    translated_text: str
    target_language: Language
    model: str | None = None
    fallback_reason: str | None = None


class TranslateRequest(BaseModel):
    text: str = Field(min_length=2, max_length=6000)
    target_language: Language
    allow_live_model: bool = True


class TranslateResponse(BaseModel):
    translated_text: str
    target_language: Language
    model: str | None = None
    fallback_reason: str | None = None
