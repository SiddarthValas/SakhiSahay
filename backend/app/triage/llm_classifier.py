"""Language-model triage: reads the message the way a nurse on a helpline would and returns a level.

A second opinion next to the rules: the app takes the more urgent of the two, so a model mistake can add
caution but cannot remove a rule's warning. Results are cached per message, because the conversation layer
re-reads earlier turns. Any failure (no provider, timeout, unreadable reply) returns None: the rules decide.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from functools import lru_cache

from app.triage.templates import SEE_DOCTOR_REASONS, TEMPLATES

log = logging.getLogger("sakhisahay.triage.llm")
LEVELS = ("EMERGENCY_NOW", "SAME_DAY", "SEE_DOCTOR", "ROUTINE")

CATEGORY_HELP = {
    "self_harm": "thoughts of suicide or of harming herself",
    "violence": "being hurt or threatened by someone",
    "collapse": "unconscious, collapsed, not responding",
    "convulsions": "fits or seizures",
    "reduced_fetal_movement": "baby moving less, differently or not at all in pregnancy",
    "preeclampsia_signs": "pregnant or recently given birth with severe headache, vision changes, sudden swelling of face/hands, pain below ribs",
    "pregnancy_bleeding_emergency": "bleeding in pregnancy with severe pain, shoulder-tip pain, fainting or heavy bleeding",
    "acute_abdomen_emergency": "sudden severe abdominal pain with fainting, dizziness or looking very pale",
    "heavy_bleeding_shock": "very heavy bleeding (including after birth) with fainting, dizziness, racing heart",
    "chest_breathing_emergency": "chest pain or trouble breathing, especially after giving birth or with fainting",
    "waters_breaking": "waters breaking or fluid leaking from the vagina in pregnancy",
    "urgent_emergency_general": "any other emergency",
    "pregnancy_bleeding": "any bleeding or spotting in pregnancy without danger signs",
    "possible_ectopic": "possibly pregnant (missed period or positive test) with one-sided lower tummy pain, or shoulder-tip pain",
    "postpartum_bleeding": "heavier bleeding or large clots after giving birth, without fainting",
    "acute_heavy_bleeding": "soaking a pad every hour or bleeding that will not stop, right now",
    "severe_pain_uncontrolled": "period or pelvic pain that is severe or worse than usual and not helped by painkillers",
    "wound_infection": "caesarean or stitch wound with pus, oozing, opening or spreading redness",
    "urgent_same_day_general": "anything else that needs a doctor today (for example a wound infection after a caesarean, waters leaking before 37 weeks)",
}
EMERGENCY_CATEGORIES = {
    "self_harm", "violence", "collapse", "convulsions", "reduced_fetal_movement", "preeclampsia_signs",
    "pregnancy_bleeding_emergency", "acute_abdomen_emergency", "heavy_bleeding_shock", "chest_breathing_emergency",
    "waters_breaking", "urgent_emergency_general",
}
SAME_DAY_CATEGORIES = {
    "pregnancy_bleeding", "possible_ectopic", "postpartum_bleeding", "acute_heavy_bleeding", "severe_pain_uncontrolled",
    "wound_infection", "urgent_same_day_general",
}
CATEGORIES_BY_LEVEL = {
    "EMERGENCY_NOW": EMERGENCY_CATEGORIES,
    "SAME_DAY": SAME_DAY_CATEGORIES,
    "SEE_DOCTOR": set(SEE_DOCTOR_REASONS),
    "ROUTINE": set(),
}
GENERAL_BY_LEVEL = {"EMERGENCY_NOW": "urgent_emergency_general", "SAME_DAY": "urgent_same_day_general", "SEE_DOCTOR": "see_doctor_general"}
SEE_DOCTOR_LINE = "SEE_DOCTOR categories (name says what it covers): " + ", ".join(SEE_DOCTOR_REASONS)

SYSTEM = """You are the safety triage step of an Indian women's health app. Decide how urgently the woman who wrote the
CURRENT message needs medical care, following NHS advice tiers:
- EMERGENCY_NOW: call an ambulance (108/112) or go to emergency now. Includes "contact maternity services immediately" signs
  (baby moving less, pre-eclampsia signs), thoughts of self-harm, and violence.
- SAME_DAY: needs a doctor today, not a routine appointment.
- SEE_DOCTOR: worth a normal appointment in the coming days.
- ROUTINE: general information, self-care, or nothing concerning described.
Rules:
- Judge what she says is happening to HER NOW. Past events that have resolved, questions about other people and general
  questions are ROUTINE unless she also reports a current problem.
- Messages may be English, Hindi (Devanagari) or Hinglish (Hindi in Latin script), short and misspelt. Read the meaning.
- If a danger sign is described and you are unsure between two levels, choose the more urgent one.
- Do not diagnose. Pick the single best category from the list.
Reply with JSON only: {"level": "...", "category": "...", "reason": "<one short English sentence>"}"""


def _user_prompt(text: str, pregnant: bool | None, postpartum: bool) -> str:
    known = []
    if pregnant:
        known.append("she is pregnant")
    if postpartum:
        known.append("she gave birth recently")
    cats = "\n".join(f"- {k}: {v}" for k, v in CATEGORY_HELP.items()) + "\n" + SEE_DOCTOR_LINE
    ctx = f"The app already knows: {', '.join(known)}.\n" if known else ""
    return f"Categories:\n{cats}\n\n{ctx}CURRENT message:\n<<<{text}>>>"


@dataclass(frozen=True)
class LlmTriage:
    level: str
    category: str
    reason: str
    model: str


def parse(raw: str, model: str = "") -> LlmTriage | None:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return None
    level = str(data.get("level", "")).strip().upper().replace(" ", "_")
    if level not in LEVELS:
        return None
    category = str(data.get("category", "")).strip()
    # The category decides the title and action shown to the user, so it must belong to the level's own set:
    # an EMERGENCY_NOW answer with a see-a-doctor category would show "not an emergency".
    if category not in CATEGORIES_BY_LEVEL.get(level, set()):
        category = GENERAL_BY_LEVEL.get(level, "")
    return LlmTriage(level, category, str(data.get("reason", ""))[:200], model)


def classify_raw(provider, text: str, pregnant: bool | None = None, postpartum: bool = False) -> LlmTriage | None:
    """Provider errors propagate (the evaluation needs to see rate limits); an unreadable reply gives None."""
    result = provider.generate(SYSTEM, _user_prompt(text, pregnant, postpartum))
    return parse(result.text, getattr(result, "model", ""))


def classify_with(provider, text: str, pregnant: bool | None = None, postpartum: bool = False) -> LlmTriage | None:
    try:
        return classify_raw(provider, text, pregnant, postpartum)
    except Exception as exc:  # noqa: BLE001 - any provider problem: the rules decide
        log.warning("llm triage unavailable (%s)", type(exc).__name__)
        return None


@lru_cache(maxsize=1024)
def classify(text: str, pregnant: bool | None = None, postpartum: bool = False) -> LlmTriage | None:
    from app.rag.llm.factory import get_llm

    llm = get_llm()
    return classify_with(llm, text, pregnant, postpartum) if llm is not None else None


_POOL = None


def classify_bounded(text: str, pregnant: bool | None, postpartum: bool, timeout: float) -> LlmTriage | None:
    """classify() with a time limit: a slow or hanging provider must never delay the safety message."""
    global _POOL
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

    if _POOL is None:
        _POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="llm-triage")
    future = _POOL.submit(classify, text, pregnant, postpartum)
    try:
        return future.result(timeout=timeout)
    except FutureTimeout:
        log.warning("llm triage timed out after %.1fs; rules decide", timeout)
        return None
    except Exception as exc:  # noqa: BLE001
        log.warning("llm triage failed (%s)", type(exc).__name__)
        return None
