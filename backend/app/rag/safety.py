"""Advisory safety notices (diagnosis and medicine requests) and the disclaimer.

Urgency triage moved to app/triage (rules + semantic matcher + stage context,
following Jha et al., CMU 2026). This module only adds advisory notices; it
never blocks a question.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

SafetyLevel = Literal["none", "advisory", "urgent"]



@dataclass
class SafetyNotice:
    level: SafetyLevel
    title: str
    message: str
    source_url: str | None = None
    source_label: str | None = None


@dataclass
class SafetyAssessment:
    level: SafetyLevel = "none"
    flags: list[str] = field(default_factory=list)
    notices: list[SafetyNotice] = field(default_factory=list)


def _rx(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(patterns), re.IGNORECASE)


_ADVISORY_RULES: list[tuple[str, re.Pattern[str], SafetyNotice]] = [
    (
        "diagnosis_request",
        _rx(
            r"\bdo i have\b", r"\bdiagnos", r"\bis it (pcos|endometriosis|cancer|pregnan|fibroid)",
            r"kya mujhe .* (hai|ho gaya|ho gayi)", r"kya (ye|yeh) .* hai", r"क्या मुझे", r"क्या (ये|यह)",
        ),
        SafetyNotice(
            level="advisory",
            title="SakhiSahay cannot diagnose",
            message=(
                "This assistant explains general, source-backed information only. Whether a symptom points to a "
                "particular condition can only be assessed by a qualified clinician who can examine you and order tests."
            ),
        ),
    ),
    (
        "medication_request",
        _rx(
            r"\b(which|what|best)\s+(medicine|tablet|pill|painkiller|drug|dose|dosage)",
            r"\bshould i take\b", r"\bcan i take\b", r"\bhow (much|many)\s+(mg|tablets?|pills?)",
            r"(kaun ?si|konsi|kya)\s+(dawai|dawa|tablet|goli|medicine)", r"(dawai|dawa|goli|tablet)\s+(lu|loon|le sakti|khau)",
            r"कौन ?सी (दवा|गोली)", r"(दवा|गोली) (लूँ|लूं|ले सकती)",
        ),
        SafetyNotice(
            level="advisory",
            title="Medicine choices need a clinician or pharmacist",
            message=(
                "SakhiSahay does not recommend specific medicines or doses. Pain relief and other treatments can be "
                "discussed with a doctor or pharmacist who knows your health history."
            ),
        ),
    ),
]


def screen_question(text: str) -> SafetyAssessment:
    """Advisory notices only (diagnosis / medicine requests).

    Urgency is decided by app/triage, which replaced the keyword "urgent" rules
    that used to live here (kept as a baseline in evaluation/legacy_keyword_safety.py).
    """
    assessment = SafetyAssessment()
    for flag, pattern, notice in _ADVISORY_RULES:
        if pattern.search(text):
            assessment.flags.append(flag)
            assessment.notices.append(notice)
    if any(n.level == "urgent" for n in assessment.notices):
        assessment.level = "urgent"
    elif assessment.notices:
        assessment.level = "advisory"
    return assessment


EDUCATIONAL_DISCLAIMER = (
    "SakhiSahay shares general health education from cited public sources. It is not a medical diagnosis, "
    "treatment plan, or a substitute for a consultation with a qualified clinician."
)
