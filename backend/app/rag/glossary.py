"""Hindi / Hinglish -> English bridge words for the keyword (BM25) half of hybrid retrieval.

The knowledge sources are in English, so a Hindi or Hinglish question shares almost no words with them. These
English equivalents are added to the keyword query only; the dense search and the relevance gate still use the
question exactly as written, so the gates are unaffected. The list covers the topics of the knowledge sources
(periods, pain, bleeding, PMS, PCOS, endometriosis, menopause, fertility, pregnancy, contraception, infections,
hygiene), not particular test questions.
"""
from __future__ import annotations

import re

# key: Devanagari word or a Latin (Hinglish) word / phrase, matched on word boundaries, lower case
GLOSSARY: dict[str, str] = {
    # periods
    "माहवारी": "period menstruation", "मासिक": "menstrual period", "पीरियड": "period", "पीरियड्स": "periods",
    "mahvari": "period menstruation", "mahwari": "period menstruation", "masik": "menstrual", "mc": "period",
    "chakra": "cycle", "चक्र": "cycle", "gap": "cycle length", "late": "late irregular", "der": "late",
    "अनियमित": "irregular", "aniyamit": "irregular", "band": "stopped absent", "nahi aaya": "missed absent period",
    # bleeding
    "खून": "bleeding blood", "khoon": "bleeding blood", "khun": "bleeding blood", "रक्तस्राव": "bleeding",
    "zyada": "heavy", "ज़्यादा": "heavy", "ज्यादा": "heavy", "bheeg": "soak pad heavy", "भीग": "soak pad heavy",
    "thakke": "clots", "थक्के": "clots", "gaanth": "clots", "dhabba": "spotting", "धब्बा": "spotting", "धब्बे": "spotting",
    "daag": "spotting", "दाग": "spotting",
    # pain and self-care
    "दर्द": "pain cramps", "dard": "pain cramps", "ऐंठन": "cramps", "ainthan": "cramps", "marod": "cramps",
    "garam": "heat hot", "गरम": "heat hot", "गर्म": "heat hot", "sikai": "heat hot water bottle", "सिकाई": "heat hot water bottle",
    "bottle": "hot water bottle", "painkiller": "painkillers ibuprofen", "goli": "tablet painkillers", "गोली": "tablet",
    "kasrat": "exercise", "vyayam": "exercise", "व्यायाम": "exercise",
    # PMS and mood
    "चिड़चिड़ापन": "irritable mood PMS", "chidchida": "irritable mood PMS", "chidchidapan": "irritable mood PMS",
    "mood": "mood swings PMS", "सूजन": "bloating swelling", "soojan": "bloating swelling", "sujan": "bloating swelling",
    "फूलना": "bloating", "breast": "breast tenderness", "स्तन": "breast tenderness", "udaas": "low mood",
    # conditions
    "pcod": "PCOS polycystic ovary syndrome", "पीसीओडी": "PCOS polycystic ovary", "पीसीओएस": "PCOS polycystic ovary syndrome",
    "बाल": "hair growth", "baal": "hair growth", "mote": "weight", "motapa": "weight obesity", "वजन": "weight", "vajan": "weight",
    "muhase": "acne", "मुहांसे": "acne", "एंडोमेट्रियोसिस": "endometriosis", "rajonivritti": "menopause",
    "रजोनिवृत्ति": "menopause", "हड्डियों": "bones osteoporosis", "haddi": "bones osteoporosis",
    "बांझपन": "infertility", "banjhpan": "infertility", "baanjhpan": "infertility", "bachcha": "pregnancy conceive fertility",
    "बच्चा": "pregnancy conceive fertility", "garbh": "pregnancy", "गर्भ": "pregnancy", "गर्भावस्था": "pregnancy",
    "गर्भवती": "pregnant", "garbhvati": "pregnant", "nalika": "fallopian tube ectopic", "नलिका": "fallopian tube ectopic",
    "prasav": "childbirth", "प्रसव": "childbirth", "delivery": "childbirth birth", "maut": "death mortality", "मौत": "death mortality",
    # contraception and infections
    "copper": "copper IUD intrauterine device", "copper t": "copper IUD intrauterine device coil", "कॉपर": "copper IUD",
    "गर्भनिरोध": "contraception", "garbhnirodh": "contraception", "nirodh": "condom contraception", "kandom": "condom",
    "infection": "infection STI", "sankraman": "infection", "संक्रमण": "infection",
    # hygiene and school
    "pad": "sanitary pad", "pads": "sanitary pads", "पैड": "sanitary pad", "sanitary": "sanitary pads hygiene",
    "safai": "hygiene", "सफाई": "hygiene", "school": "school girls", "ladkiyon": "girls adolescent", "लड़कियों": "girls adolescent",
    "kishori": "adolescent", "किशोरी": "adolescent",
}

_PATTERNS = sorted(GLOSSARY, key=len, reverse=True)
_RX = re.compile(r"(?<![\wऀ-ॿ])(" + "|".join(re.escape(k) for k in _PATTERNS) + r")(?![\wऀ-ॿ])")


def english_bridge(question: str) -> str:
    """English words for the Hindi / Hinglish terms in the question ('' when there are none)."""
    found = []
    for m in _RX.finditer(question.lower()):
        for w in GLOSSARY[m.group(1)].split():
            if w not in found:
                found.append(w)
    return " ".join(found)
