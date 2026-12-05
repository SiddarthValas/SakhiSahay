"""Fuse the photo result with the user's own tracker history.

This is a transparent decision rule, NOT a learned model: no public dataset has
both eyelid photos and menstrual history, so there is nothing to train a joint
model on. Each tracker factor is a documented cause or symptom of iron-deficiency
anaemia (NHS "Iron deficiency anaemia": heavy periods and pregnancy are common
causes, tiredness is the main symptom; NHS "Heavy periods": bleeding for more
than 7 days).

Rule (a tracker factor can raise the advice by one step, never lower it):

    photo        no tracker factor     >= 1 tracker factor
    unlikely     no_clear_signs        consider_test
    borderline   consider_test         get_tested
    likely       get_tested            get_tested

Pregnant or postpartum users always get "get_tested" wording, because Hb is
part of routine antenatal/postnatal care and the model's label (WHO non-pregnant
threshold) does not apply to pregnancy.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from app.db import models

LOOKBACK_DAYS = 120
FATIGUE_WINDOW_DAYS = 30
FATIGUE_MIN_DAYS = 3
LONG_PERIOD_DAYS = 7

OUTCOMES = ("no_clear_signs", "consider_test", "get_tested")


@dataclass
class TrackerFactor:
    key: str
    evidence: str


@dataclass
class Fused:
    outcome: str
    factors: list[TrackerFactor] = field(default_factory=list)
    raised_by_tracker: bool = False


def tracker_risk_factors(
    periods: list[models.PeriodRecord],
    symptoms: list[models.SymptomRecord],
    life_stage: str | None = None,
    today: date | None = None,
) -> list[TrackerFactor]:
    today = today or date.today()
    since = today - timedelta(days=LOOKBACK_DAYS)
    out: list[TrackerFactor] = []

    recent = [p for p in periods if p.start_date >= since]
    heavy_periods = sum(1 for p in recent if p.flow == "heavy")
    heavy_days = len({s.record_date for s in symptoms if s.symptom == "heavy_bleeding" and s.record_date >= since})
    if heavy_periods or heavy_days:
        parts = []
        if heavy_periods:
            parts.append(f"{heavy_periods} period(s) logged as heavy")
        if heavy_days:
            parts.append(f"heavy bleeding logged on {heavy_days} day(s)")
        out.append(TrackerFactor("heavy_periods", "tracker: " + " and ".join(parts) + " in the last 4 months"))

    long_ones = [p for p in recent if p.end_date and (p.end_date - p.start_date).days + 1 > LONG_PERIOD_DAYS]
    if long_ones:
        longest = max((p.end_date - p.start_date).days + 1 for p in long_ones)
        out.append(TrackerFactor("long_periods", f"tracker: a period lasting {longest} days (more than 7) in the last 4 months"))

    fatigue_since = today - timedelta(days=FATIGUE_WINDOW_DAYS)
    fatigue_days = len({s.record_date for s in symptoms if s.symptom == "fatigue" and s.record_date >= fatigue_since})
    if fatigue_days >= FATIGUE_MIN_DAYS:
        out.append(TrackerFactor("frequent_fatigue", f"tracker: tiredness logged on {fatigue_days} days in the last 30 days"))

    if life_stage in ("pregnant", "postpartum"):
        out.append(TrackerFactor(life_stage, f"life stage you selected: {life_stage}"))
    return out


def fuse(photo_zone: str, factors: list[TrackerFactor]) -> Fused:
    base = {"unlikely": 0, "borderline": 1, "likely": 2}[photo_zone]
    keys = {f.key for f in factors}
    level = base
    if factors:
        level = min(base + 1, 2)
    if keys & {"pregnant", "postpartum"}:
        level = 2
    return Fused(outcome=OUTCOMES[level], factors=factors, raised_by_tracker=level > base)


# ---------------------------------------------------------------- user text

URGENT = {
    "en": "If you feel breathless at rest, have chest pain or faint, get medical help today (call 108).",
    "hi": "अगर आराम करते समय भी साँस फूले, सीने में दर्द हो या बेहोशी आए, तो आज ही डॉक्टर को दिखाएँ (108 पर कॉल करें)।",
    "hinglish": "Agar aaram karte hue bhi saans phoole, chest pain ho ya behoshi aaye, toh aaj hi doctor ko dikhayein (108 call karein).",
}

NOT_DIAGNOSIS = {
    "en": "A photo cannot diagnose anaemia. Only a haemoglobin (Hb) blood test can.",
    "hi": "फ़ोटो से एनीमिया का पता पक्का नहीं होता। यह सिर्फ़ हीमोग्लोबिन (Hb) ब्लड टेस्ट से पता चलता है।",
    "hinglish": "Photo se anaemia pakka pata nahi chalta. Yeh sirf haemoglobin (Hb) blood test se pata chalta hai.",
}

WHERE_TO_TEST = {
    "en": "Hb tests are offered at government health centres (Ayushman Arogya Mandir or PHC) under Anemia Mukt Bharat.",
    "hi": "एनीमिया मुक्त भारत के तहत सरकारी स्वास्थ्य केंद्र (आयुष्मान आरोग्य मंदिर या PHC) में Hb टेस्ट होता है।",
    "hinglish": "Anemia Mukt Bharat ke tahat sarkari health centre (Ayushman Arogya Mandir ya PHC) mein Hb test hota hai.",
}

HEADLINE = {
    "no_clear_signs": {
        "en": "No clear signs of pale eyelids in this photo.",
        "hi": "इस फ़ोटो में पलक के अंदर पीलापन साफ़ नहीं दिखा।",
        "hinglish": "Is photo mein palak ke andar peelapan saaf nahi dikha.",
    },
    "consider_test": {
        "en": "Your result is in between. A haemoglobin test is worth doing.",
        "hi": "आपका नतीजा बीच में है। एक बार हीमोग्लोबिन टेस्ट करवा लेना अच्छा रहेगा।",
        "hinglish": "Aapka result beech mein hai. Ek baar haemoglobin test karwa lena accha rahega.",
    },
    "get_tested": {
        "en": "Your inner eyelid looks pale. Please get a haemoglobin test in the next 1-2 weeks.",
        "hi": "आपकी पलक का अंदरूनी हिस्सा पीला दिखता है। अगले 1-2 हफ़्तों में हीमोग्लोबिन टेस्ट करवाएँ।",
        "hinglish": "Aapki palak ka andar wala hissa peela dikhta hai. Agle 1-2 hafte mein haemoglobin test karwayein.",
    },
}

NO_CLEAR_CAVEAT = {
    "en": "A photo can miss anaemia, and it is common in India, so test if you often feel tired or breathless.",
    "hi": "फ़ोटो से एनीमिया छूट भी सकता है और भारत में यह आम है, इसलिए अक्सर थकान या साँस फूलने पर टेस्ट करवाएँ।",
    "hinglish": "Photo se anaemia chhoot bhi sakta hai aur India mein yeh common hai, isliye aksar thakaan ya saans phoolne par test karwayein.",
}

PREGNANCY = {
    "en": "In pregnancy and after delivery, Hb should be checked at your antenatal or postnatal visits. Show this result there.",
    "hi": "गर्भावस्था में और डिलीवरी के बाद Hb जाँच ANC/PNC विज़िट में होनी चाहिए। यह नतीजा वहाँ दिखाएँ।",
    "hinglish": "Pregnancy mein aur delivery ke baad Hb check ANC/PNC visit mein hona chahiye. Yeh result wahan dikhayein.",
}


def advice_lines(fused: Fused, lang: str = "en") -> list[str]:
    lang = lang if lang in URGENT else "en"
    lines = [HEADLINE[fused.outcome][lang]]
    if fused.outcome == "no_clear_signs":
        lines.append(NO_CLEAR_CAVEAT[lang])
    else:
        lines.append(WHERE_TO_TEST[lang])
    if any(f.key in ("pregnant", "postpartum") for f in fused.factors):
        lines.append(PREGNANCY[lang])
    lines.append(NOT_DIAGNOSIS[lang])
    lines.append(URGENT[lang])
    return lines
