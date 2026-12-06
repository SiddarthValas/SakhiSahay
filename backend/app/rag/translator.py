"""Lightweight Hinglish/Hindi query normalization and on-demand answer language switching.

Design constraints:
- Never replaces or alters safety triage (triage always runs on the user's raw words).
- Only uses the configured LLM when Live AI is allowed; degrades cleanly when offline.
- Preserves inline [S#] citation markers verbatim when translating an answer between
  English, Hinglish, and Hindi.
"""
from __future__ import annotations

import logging
import re

from app.rag.language import LANGUAGE_INSTRUCTIONS, LANGUAGE_LABELS, Language
from app.rag.llm.base import LLMUnavailable
from app.rag.llm.factory import get_llm

log = logging.getLogger("sakhisahay.translator")

_CITE_RE = re.compile(r"\[S\d{1,2}\]")

_QUERY_NORM_SYSTEM = (
    "You convert Indian women's health questions written in Hinglish or Hindi into a concise, "
    "plain English search query (maximum 15 words) for retrieving WHO/NHS/CDC/ICMR medical passages. "
    "Output ONLY the English search query—no explanation, no quotes, no punctuation fluff."
)

_ANSWER_TRANSLATE_SYSTEM = """You translate a verified women's health educational answer into the requested target language.

Rules:
1. Keep every factual claim, warning sign, and medical meaning identical. Do not add new medical claims or advice.
2. Preserve EVERY inline citation marker (such as [S1], [S2]) verbatim and in the corresponding sentences.
3. Preserve markdown formatting (bullet points, bold text) cleanly.
4. {language_instruction}"""


def normalize_query_to_english(question: str, language: Language, allow_live_model: bool = True) -> str | None:
    """Return a short English search expansion for a Hinglish/Hindi question when Live AI is on."""
    if language == "en" or not allow_live_model:
        return None
    llm = get_llm()
    if llm is None:
        return None
    try:
        res = llm.generate(_QUERY_NORM_SYSTEM, f"Question ({LANGUAGE_LABELS[language]}): {question.strip()}")
        cleaned = " ".join(res.text.strip().strip('"').strip("'").split())
        if not cleaned or len(cleaned) > 180:
            return None
        return cleaned
    except LLMUnavailable as exc:
        log.info("query normalization skipped (llm unavailable: %s)", exc.reason)
        return None
    except Exception:  # noqa: BLE001
        log.warning("query normalization failed unexpectedly", exc_info=True)
        return None


def translate_answer_text(
    text: str,
    target_language: Language,
    allow_live_model: bool = True,
) -> tuple[str, str | None, str | None]:
    """Translate an existing answer into target_language while preserving [S#] markers.

    Returns (translated_text, model_name, fallback_reason).
    """
    if not allow_live_model:
        return text, None, "Live AI is turned off, so automatic translation is unavailable."
    llm = get_llm()
    if llm is None:
        return text, None, "No live language model is configured for translation."

    original_markers = set(_CITE_RE.findall(text))
    system = _ANSWER_TRANSLATE_SYSTEM.format(language_instruction=LANGUAGE_INSTRUCTIONS[target_language])
    user = f"Target language: {LANGUAGE_LABELS[target_language]}\n\nText to translate:\n{text.strip()}"
    try:
        res = llm.generate(system, user)
    except LLMUnavailable as exc:
        return text, None, exc.reason

    translated = res.text.strip()
    if not translated:
        return text, None, "Translation returned empty text."

    # Verify citation markers were not invented or dropped
    new_markers = set(_CITE_RE.findall(translated))
    if original_markers and (not new_markers.issubset(original_markers)):
        return text, None, "Translation altered citation markers, so the original answer was kept."

    return translated, res.model, None
