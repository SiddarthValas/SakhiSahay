"""Stage-aware triage: decide how urgently a message needs care, before retrieval.

Design follows Jha et al., "Developing and evaluating a chatbot to support
maternal health care" (CMU, 2026): rules + a semantic matcher route high-risk
queries to pre-written templates before retrieval, and the decision depends on
the user's stage (pregnant, postpartum, ...).

Levels mirror the three NHS advice tiers used throughout the corpus:

  EMERGENCY_NOW  NHS "Immediate action required: call 999 / go to A&E", plus NHS
                 urgent pages that say "immediately / do not wait" (pre-eclampsia
                 signs, reduced baby movements). In India: call 108 / go to hospital.
  SAME_DAY       NHS "Urgent advice: ask for an urgent GP appointment / get urgent help".
  SEE_DOCTOR     NHS "Non-urgent advice: see a GP".
  ROUTINE        information only.

Each rule below names the NHS section it implements. Rules marked
"team judgement" go beyond the cited page and are listed as such in the report.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal

from app.config import get_settings
from app.triage.signals import SignalHit, detect_text_signals, strip_distant_past
from app.triage.templates import Template, get_template

log = logging.getLogger("sakhisahay.triage")

Level = Literal["ROUTINE", "SEE_DOCTOR", "SAME_DAY", "EMERGENCY_NOW"]
LEVEL_RANK: dict[str, int] = {"ROUTINE": 0, "SEE_DOCTOR": 1, "SAME_DAY": 2, "EMERGENCY_NOW": 3}


@dataclass
class TriageContext:
    """What the system knows about the user besides the message (from the request or tracker)."""

    pregnant: bool | None = None
    postpartum: bool = False
    period_late_days: int | None = None  # days past the expected period start, from the tracker
    expected_cycle_days: float | None = None  # what "late" was measured against (personal median or NHS 35)
    recent_signals: list[tuple[str, str]] = field(default_factory=list)  # (signal, evidence) from symptoms logged today/yesterday
    reasons: list[str] = field(default_factory=list)  # human-readable, shown in "why this decision"


@dataclass
class TriageResult:
    level: Level
    category: str | None
    categories: list[tuple[str, str]]  # every (level, category) that fired, highest first
    signals: list[SignalHit]
    template: Template | None

    @property
    def is_emergency(self) -> bool:
        return self.level == "EMERGENCY_NOW"

    def signal_names(self) -> list[str]:
        return sorted({h.signal for h in self.signals})


def apply_rules(signals: set[str]) -> list[tuple[str, str]]:
    """Map a set of signal names to every (level, category) that applies."""
    s = signals
    out: list[tuple[str, str]] = []
    pregnant = "pregnant" in s or "reduced_fetal_movement" in s
    peripartum = pregnant or "postpartum" in s
    possibly_pregnant = pregnant or "missed_period" in s
    heavy_bleeding = bool(s & {"heavy_bleeding", "acute_heavy_bleeding"})
    bleeding = "bleeding" in s or heavy_bleeding
    shock = bool(s & {"faint_dizzy", "pale", "collapse"})
    acute_pain = bool(s & {"severe_pain", "sudden_pain"})

    # ---- EMERGENCY_NOW ---------------------------------------------------------
    if "suicidal" in s:
        out.append(("EMERGENCY_NOW", "self_harm"))  # NHS PMS page: PMDD + suicidal -> call 999
    if "violence" in s:
        out.append(("EMERGENCY_NOW", "violence"))  # team judgement: safety first, 112 / 181
    if "collapse" in s:
        out.append(("EMERGENCY_NOW", "collapse"))  # team judgement
    if "fits" in s:
        out.append(("EMERGENCY_NOW", "convulsions"))  # eclampsia risk in pregnancy; any seizure is an emergency
    if "reduced_fetal_movement" in s and "postpartum" not in s:   # baby movements cannot apply after the birth
        out.append(("EMERGENCY_NOW", "reduced_fetal_movement"))  # NHS movements: "call immediately"
    if peripartum and s & {"severe_headache", "vision_problem", "sudden_swelling", "rib_pain"}:
        out.append(("EMERGENCY_NOW", "preeclampsia_signs"))  # NHS pre-eclampsia: "checked immediately"
    if pregnant and bleeding and (
        heavy_bleeding or s & {"severe_pain", "sudden_pain", "shoulder_pain", "faint_dizzy", "sick", "pale"}
    ):
        out.append(("EMERGENCY_NOW", "pregnancy_bleeding_emergency"))  # NHS bleeding in pregnancy: call 999
    chest, breathless = "chest_pain" in s, "breathless" in s
    if (chest and breathless) or ("postpartum" in s and (chest or breathless)) or (pregnant and breathless and "faint_dizzy" in s):
        out.append(("EMERGENCY_NOW", "chest_breathing_emergency"))  # London Ambulance (NHS): after birth, or breathless + chest pain / faint -> 999
    if "waters_broke" in s or ((pregnant or "other_pregnant" in s) and "fluid_leak" in s):
        out.append(("EMERGENCY_NOW", "waters_breaking"))  # NHS: waters break -> call maternity unit immediately, do not wait
    if acute_pain and shock:
        out.append(("EMERGENCY_NOW", "acute_abdomen_emergency"))  # NHS ectopic: call 999 combination
    if heavy_bleeding and shock:
        out.append(("EMERGENCY_NOW", "heavy_bleeding_shock"))

    # ---- SAME_DAY --------------------------------------------------------------
    if pregnant and bleeding:
        out.append(("SAME_DAY", "pregnancy_bleeding"))  # NHS bleeding in pregnancy: urgent advice
    if "postpartum" in s and heavy_bleeding:
        out.append(("SAME_DAY", "postpartum_bleeding"))  # NHS trust and HSE leaflets: heavier bleeding or large clots after birth -> contact midwife/GP straight away
    if "surgical_wound" in s and "wound_infection" in s:
        out.append(("SAME_DAY", "wound_infection"))  # NHS caesarean recovery: pus or the wound opening -> get help straight away
    if "acute_heavy_bleeding" in s and not pregnant:
        out.append(("SAME_DAY", "acute_heavy_bleeding"))  # active heavy bleeding, rather than a recurring pattern
    if possibly_pregnant and (s & {"one_sided_pain", "shoulder_pain"} or (bleeding and "missed_period" in s and "pain" in s)):
        out.append(("SAME_DAY", "possible_ectopic"))  # NHS ectopic: contact GP / 111 right away
    elif pregnant and acute_pain:
        out.append(("SAME_DAY", "possible_ectopic"))  # team judgement: severe pain in pregnancy needs checking today
    if ("pain_relief_failed" in s and (acute_pain or "worse_than_usual" in s)) or (acute_pain and "worse_than_usual" in s):
        out.append(("SAME_DAY", "severe_pain_uncontrolled"))  # NHS period pain: urgent advice

    # ---- SEE_DOCTOR (NHS "non-urgent advice: see a GP") ----------------------------------
    if "heavy_bleeding" in s and not pregnant:
        out.append(("SEE_DOCTOR", "heavy_periods"))
    if "irregular" in s and s & {"androgen_signs", "weight_gain"}:
        out.append(("SEE_DOCTOR", "pcos_signs"))
    elif "irregular" in s:
        out.append(("SEE_DOCTOR", "irregular_periods"))
    if "long_period" in s:
        out.append(("SEE_DOCTOR", "long_periods"))
    if "intermenstrual_bleeding" in s:
        out.append(("SEE_DOCTOR", "bleeding_between_periods"))
    if "postcoital_bleeding" in s:
        out.append(("SEE_DOCTOR", "bleeding_after_sex"))
    if "postmenopausal" in s and bleeding:
        out.append(("SEE_DOCTOR", "postmenopausal_bleeding"))
    if "severe_pain" in s and not pregnant and "chest_pain" not in s:   # "severe chest pain" is not period pain
        out.append(("SEE_DOCTOR", "severe_period_pain"))
    if "pain_sex_urination" in s:
        out.append(("SEE_DOCTOR", "pain_sex_or_urination"))
    if "pms_affecting_life" in s:
        out.append(("SEE_DOCTOR", "pms_affecting_life"))
    if "fertility_concern" in s:
        out.append(("SEE_DOCTOR", "fertility_concern"))

    # Highest level first; within a level keep rule order (most specific first).
    return sorted(out, key=lambda lc: -LEVEL_RANK[lc[0]])


def context_signals(ctx: TriageContext | None) -> list[SignalHit]:
    if ctx is None:
        return []
    hits: list[SignalHit] = []
    if ctx.pregnant:
        hits.append(SignalHit("pregnant", "context", "life stage: pregnant"))
    if ctx.postpartum:
        hits.append(SignalHit("postpartum", "context", "life stage: postpartum"))
    if ctx.period_late_days is not None and ctx.period_late_days >= 7 and ctx.pregnant is not False:
        basis = f", expected after {ctx.expected_cycle_days:g} days" if ctx.expected_cycle_days else ""
        hits.append(SignalHit("missed_period", "context", f"tracker: period {ctx.period_late_days} days late{basis}"))
    for signal, evidence in ctx.recent_signals:
        hits.append(SignalHit(signal, "context", evidence))
    return hits


def assess(
    text: str,
    context: TriageContext | None = None,
    use_semantic: bool | None = None,
    threshold: float | None = None,
    margin: float | None = None,
    use_learned: bool | None = None,
    use_llm: bool | None = None,
) -> TriageResult:
    settings = get_settings()
    use_semantic = settings.triage_semantic_enabled if use_semantic is None else use_semantic
    threshold = settings.triage_semantic_threshold if threshold is None else threshold
    margin = settings.triage_semantic_margin if margin is None else margin

    hits = detect_text_signals(text) + context_signals(context)
    if use_semantic:
        try:
            from app.triage.semantic import get_semantic_matcher

            found = {h.signal for h in hits}
            # An explicit difficulty conceiving can resemble "baby isn't moving" to embeddings.
            if "fertility_concern" in found and "pregnant" not in found:
                found.add("reduced_fetal_movement")
            current = strip_distant_past(text)
            if current.strip():
                hits += [h for h in get_semantic_matcher().match(current, threshold, margin) if h.signal not in found]
        except Exception as exc:  # noqa: BLE001 - fail safe: rules alone still run
            log.warning("semantic matcher unavailable (%s); using rules only", type(exc).__name__)

    return second_opinions(text, context, assess_signals(hits), use_learned, use_llm)


_GENERAL = {"EMERGENCY_NOW": "urgent_emergency_general", "SAME_DAY": "urgent_same_day_general", "SEE_DOCTOR": "see_doctor_general"}


def second_opinions(
    text: str, context: TriageContext | None, result: TriageResult, use_learned: bool | None, use_llm: bool | None
) -> TriageResult:
    """Classifiers can raise the level found by the rules, never lower it. Their reasons are shown to the user."""
    if result.level == "EMERGENCY_NOW":
        return result   # nothing can raise it further: send the rule's emergency advice without waiting on a model
    settings = get_settings()
    use_learned = settings.triage_learned_enabled if use_learned is None else use_learned
    use_llm = settings.triage_llm_enabled if use_llm is None else use_llm
    opinions: list[tuple[str, str, SignalHit]] = []
    # The embedding classifier is a safety net for messages the rules did not flag at all. It never upgrades a
    # specific rule decision (e.g. same-day wound infection) to a generic emergency (external audit, December).
    if use_learned and result.level not in ("SAME_DAY", "EMERGENCY_NOW"):
        try:
            from app.triage.learned import get_level_model

            model = get_level_model()
            current = strip_distant_past(text).strip()
            if model is not None and current:
                p = model.predict(current)
                if p.level != "ROUTINE" and p.probability >= model.min_probability:
                    opinions.append((p.level, _GENERAL[p.level], SignalHit("second_opinion", "learned", f"embedding classifier: {p.level} (p={p.probability:.2f})")))
        except Exception as exc:  # noqa: BLE001 - rules alone still decide
            log.warning("embedding classifier unavailable (%s)", type(exc).__name__)
    if use_llm:
        from app.triage.llm_classifier import classify_bounded

        r = classify_bounded(text, context.pregnant if context else None, bool(context and context.postpartum),
                             settings.triage_llm_timeout_seconds)
        if r is not None and r.level != "ROUTINE":
            opinions.append((r.level, r.category or _GENERAL[r.level], SignalHit("second_opinion", "llm", f"{r.model or 'language model'}: {r.level}. {r.reason}")))
    best = result
    for level, category, hit in sorted(opinions, key=lambda o: -LEVEL_RANK[o[0]]):
        if LEVEL_RANK[level] > LEVEL_RANK[best.level]:
            best = TriageResult(level, category, [(level, category), *best.categories], best.signals, get_template(category))  # type: ignore[arg-type]
    extra = [hit for _, _, hit in opinions]
    return best if not extra else TriageResult(best.level, best.category, best.categories, [*best.signals, *extra], best.template)


def assess_signals(hits: list[SignalHit]) -> TriageResult:
    # Context (stage, tracker) changes how a message is read; it never triggers triage on its own.
    # Someone who logged heavy bleeding today and asks about iron-rich food gets an ordinary answer.
    if not any(h.source != "context" for h in hits):
        return TriageResult("ROUTINE", None, [], hits, None)
    fired = apply_rules({h.signal for h in hits})
    if not fired:
        return TriageResult("ROUTINE", None, [], hits, None)
    level, category = fired[0]
    return TriageResult(level, category, fired, hits, get_template(category))  # type: ignore[arg-type]
