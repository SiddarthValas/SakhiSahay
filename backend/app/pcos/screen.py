"""Score the PCOS self-check, filling what the tracker already knows.

Cycle regularity from the tracker follows the 2023 International Evidence-based
PCOS Guideline definition for adults (> 3 years after the first period):
cycles shorter than 21 or longer than 35 days, or any cycle over 90 days.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from app.db import models
from app.pcos.model import LABELS, load_model

MIN_AGE = 18                 # adolescent criteria differ; the model was trained on ages 20-48
TRACKER_WINDOW_DAYS = 365
MIN_CYCLES_FOR_REGULARITY = 2
MIN_PERIODS_FOR_DURATION = 2
LIFESTYLE = {"fast_food", "regular_exercise"}   # small, confounded weights: never shown as reasons
SIGNS = ("irregular_cycles", "weight_gain", "hair_growth", "skin_darkening", "hair_loss", "pimples")
# 2023 International PCOS Guideline: 20 or more follicles in at least one ovary (on adequate imaging) is
# polycystic ovarian morphology. The model uses the total of both ovaries as one input; it is shown as a reason
# only when one ovary alone reaches 20, never as a label.
FOLLICLE_CRITERION = 20
# The guideline advises against ovarian ultrasound for diagnosis within 8 years of the first period. Without that
# answer, under 21 is treated as possibly within 8 years (first period around 13).
MIN_GYN_AGE_FOR_ULTRASOUND = 8
ULTRASOUND_NOT_USED = {
    "en": "Your follicle counts were not used: within 8 years of a first period, ovaries often look polycystic on ultrasound in healthy young women, so the 2023 guideline advises against using it.",
    "hi": "आपके फॉलिकल की गिनती इस्तेमाल नहीं की गई: पहली माहवारी के 8 साल के अंदर स्वस्थ युवतियों में भी अंडाशय अल्ट्रासाउंड पर ऐसे दिख सकते हैं, इसलिए 2023 की गाइडलाइन इसकी सलाह नहीं देती।",
    "hinglish": "Aapke follicle count use nahi kiye gaye: pehli period ke 8 saal ke andar healthy young ladkiyon mein bhi ovaries ultrasound par aisi dikh sakti hain, isliye 2023 guideline iski salah nahi deti.",
}


class NotScorable(ValueError):
    pass


@dataclass
class Derived:
    irregular_cycles: bool | None = None
    irregular_evidence: str | None = None
    period_days: float | None = None
    period_evidence: str | None = None


@dataclass
class PcosResult:
    probability: float
    zone: str
    reasons: list[str]
    filled_from_tracker: list[str] = field(default_factory=list)
    bmi: float = 0.0
    used_ultrasound: bool = False
    ultrasound_skipped: bool = False


def derive_from_tracker(periods: list[models.PeriodRecord], today: date | None = None) -> Derived:
    today = today or date.today()
    out = Derived()
    starts = sorted(p.start_date for p in periods if p.start_date >= today - timedelta(days=TRACKER_WINDOW_DAYS))
    lengths = [(b - a).days for a, b in zip(starts, starts[1:])]
    if len(lengths) >= MIN_CYCLES_FOR_REGULARITY:
        odd = [n for n in lengths if n < 21 or n > 35]
        out.irregular_cycles = bool(odd)
        out.irregular_evidence = (
            f"tracker: {len(odd)} of your last {len(lengths)} cycles were outside 21-35 days ({', '.join(map(str, odd))} days)"
            if odd
            else f"tracker: your last {len(lengths)} cycles were all 21-35 days"
        )
    durations = [(p.end_date - p.start_date).days + 1 for p in periods if p.end_date and p.start_date >= today - timedelta(days=TRACKER_WINDOW_DAYS)]
    if len(durations) >= MIN_PERIODS_FOR_DURATION:
        out.period_days = round(sum(durations) / len(durations), 1)
        out.period_evidence = f"tracker: your periods last {out.period_days} days on average ({len(durations)} periods)"
    return out


def score(answers: dict, derived: Derived) -> PcosResult:
    """answers: age, height_cm, weight_kg, the five signs, fast_food, regular_exercise,
    and optionally irregular_cycles / period_days (used when the tracker cannot say)."""
    if answers["age"] < MIN_AGE:
        raise NotScorable("under_18")
    filled = []
    irregular = derived.irregular_cycles
    if irregular is None:
        irregular = answers.get("irregular_cycles")
    else:
        filled.append(derived.irregular_evidence)
    period_days = derived.period_days
    if period_days is None:
        period_days = answers.get("period_days")
    else:
        filled.append(derived.period_evidence)
    if irregular is None or period_days is None:
        raise NotScorable("missing_cycle_info")

    bmi = answers["weight_kg"] / (answers["height_cm"] / 100) ** 2
    values = {
        "age": float(answers["age"]),
        "bmi": bmi,
        "irregular_cycles": float(bool(irregular)),
        "period_days": float(period_days),
        **{k: float(bool(answers[k])) for k in ("weight_gain", "hair_growth", "skin_darkening", "hair_loss", "pimples", "fast_food", "regular_exercise")},
    }
    ultrasound = answers.get("follicles_left") is not None and answers.get("follicles_right") is not None
    gyn_age = answers.get("years_since_first_period")
    ultrasound_skipped = ultrasound and (
        (gyn_age is not None and gyn_age < MIN_GYN_AGE_FOR_ULTRASOUND) or (gyn_age is None and answers["age"] < 21)
    )
    if ultrasound_skipped:
        ultrasound = False
    if ultrasound:
        values["follicles"] = float(answers["follicles_left"] + answers["follicles_right"])
    model = load_model(variant="ultrasound" if ultrasound else "self")
    p = model.probability(values)
    # Reasons shown to the user: only the signs she reported (and a raised follicle count), in order of weight.
    reasons = [
        LABELS[f]
        for f, c in model.contributions(values)
        if c > 0 and f in SIGNS and values[f] == 1.0
    ][:3]
    if ultrasound and max(answers["follicles_left"], answers["follicles_right"]) >= FOLLICLE_CRITERION:
        reasons = [LABELS["follicles"], *reasons][:3]
    return PcosResult(p, model.zone(p), reasons, filled, round(bmi, 1), ultrasound, ultrasound_skipped)


ADVICE = {
    "low": {
        "en": "Your answers do not suggest PCOS. If your periods become irregular or new symptoms appear, check again or talk to a doctor.",
        "hi": "आपके जवाबों से PCOS के संकेत नहीं दिखते। अगर पीरियड अनियमित हों या नए लक्षण दिखें, तो फिर से जाँचें या डॉक्टर से बात करें।",
        "hinglish": "Aapke jawabon se PCOS ke signs nahi dikhte. Agar periods irregular hon ya naye symptoms aayein, toh phir se check karein ya doctor se baat karein.",
    },
    "moderate": {
        "en": "Some of your answers are linked with PCOS. It is worth mentioning them to a gynaecologist at your next visit.",
        "hi": "आपके कुछ जवाब PCOS से जुड़े हैं। अगली बार स्त्री रोग विशेषज्ञ (गायनेकोलॉजिस्ट) से इनका ज़िक्र ज़रूर करें।",
        "hinglish": "Aapke kuch jawab PCOS se jude hain. Agli baar gynaecologist se inka zikr zaroor karein.",
    },
    "high": {
        "en": "Your answers are similar to those of women who had PCOS. Please see a gynaecologist; PCOS is common and very treatable.",
        "hi": "आपके जवाब उन महिलाओं जैसे हैं जिन्हें PCOS था। कृपया गायनेकोलॉजिस्ट को दिखाएँ; PCOS आम है और इसका इलाज संभव है।",
        "hinglish": "Aapke jawab un mahilaon jaise hain jinhe PCOS tha. Please gynaecologist ko dikhayein; PCOS common hai aur iska ilaaj ho sakta hai.",
    },
}
DIAGNOSIS_NOTE = {
    "en": "Only a doctor can diagnose PCOS, usually with your cycle history, a check for excess male hormones (signs or a blood test) and sometimes an ultrasound.",
    "hi": "PCOS की पुष्टि सिर्फ़ डॉक्टर कर सकते हैं, आमतौर पर पीरियड के इतिहास, पुरुष हार्मोन की जाँच (लक्षण या ब्लड टेस्ट) और कभी-कभी अल्ट्रासाउंड से।",
    "hinglish": "PCOS ki pushti sirf doctor kar sakte hain, aam taur par period history, male hormones ki jaanch (symptoms ya blood test) aur kabhi-kabhi ultrasound se.",
}


def advice(zone: str, lang: str = "en") -> list[str]:
    lang = lang if lang in DIAGNOSIS_NOTE else "en"
    return [ADVICE[zone][lang], DIAGNOSIS_NOTE[lang]]
