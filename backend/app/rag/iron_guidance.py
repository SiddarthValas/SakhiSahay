"""Cited, general guidance for personal questions about starting iron."""

from __future__ import annotations

import re

from app.rag.language import Language
from app.schemas.chat import SourceRef

_IRON = re.compile(
    r"\biron\s+(?:(?:ki|ka|ke)\s+)?(?:tablets?|pills?|supplements?|capsules?|syrup|tonic|injections?|goli|goliyan|dawai|dawa)\b"
    r"|\b(?:start(?:ing)?|take|taking|on)\s+iron\b|\bferrous\b|\bifa\s+tablets?\b"
    r"|आयरन की गोली|आयरन की गोलियाँ|आयरन की गोलियां|आयरन टैबलेट|आयरन की दवा|आयरन",
    re.IGNORECASE,
)
# A question about HER taking iron (not a general fact question such as "what does iron do?").
_PERSONAL_START = re.compile(
    r"\b(?:shall|should|can|may|could)\s+i\s+(?:start\s+(?:taking\s+)?|take\s+|use\s+|be\s+taking\s+|try\s+)"
    r"|\bdo i need\b|\bdo i have to\b|\b(?:take|start|le|lu|loon|lun|khau|khaun)\s+(?:karun|kya|sak\w*|chahiye)\b"
    r"|\b(?:would|will|could|might|does|do|can)\b.{0,40}\b(?:help|work|fix|be good|be safe|be ok(?:ay)?)\b.{0,12}\b(?:me|my|i)\b"
    r"|\bis it (?:ok(?:ay)?|safe|fine|good|wise)\s+(?:for me\s+)?to\s+(?:take|start)\b"
    r"|\b(?:mujhe|main|mai|kya mujhe)\b.{0,30}\b(?:leni|lena|lu|loon|lun|khani|khana)\b"
    r"|\b(?:fayda|faayda|madad)\b.{0,20}\b(?:hoga|karegi|karega|milega)\b"
    r"|क्या (?:मैं|मुझे)|लेनी चाहिए|ले लूँ|ले लूं|फायदा होगा|फ़ायदा होगा|मदद करेगी",
    re.IGNORECASE,
)
_ANSWER = {
    "en": "Ask a clinician whether iron tablets are appropriate for you. They can use a blood test to check for anaemia and look into what might be causing it. If you have been having heavy periods, mention that when you speak to them. [S1]",
    "hi": "डॉक्टर से पूछें कि आयरन की गोलियाँ आपके लिए सही हैं या नहीं। वे खून की जाँच से एनीमिया का पता लगा सकते हैं और उसका कारण देख सकते हैं। अगर आपकी माहवारी में ज़्यादा खून आता है, तो उन्हें यह भी बताएँ। [S1]",
    "hinglish": "Doctor se poochhein ki iron tablets aapke liye sahi hain ya nahi. Woh blood test se anaemia check kar sakte hain aur uski wajah dekh sakte hain. Agar aapke periods heavy rahe hain, toh unhe yeh bhi bataayein. [S1]",
}
_SOURCE = SourceRef(
    ref=1,
    source_id="nhs-iron-deficiency-anaemia",
    title="Iron deficiency anaemia",
    publisher="NHS (UK)",
    url="https://www.nhs.uk/conditions/iron-deficiency-anaemia/",
    doc_type="patient_guidance",
    topic="anaemia",
    section="What happens at your appointment and treatment",
    excerpt="The NHS describes blood testing for anaemia, looking for causes such as heavy periods, and clinician-recommended iron treatment when indicated.",
    score=None,
    accessed_date=None,
    updated_date=None,
    cited=True,
)


def iron_start_guidance(question: str, language: Language) -> tuple[str, SourceRef] | None:
    if _IRON.search(question) and _PERSONAL_START.search(question):
        return _ANSWER[language], _SOURCE
    return None
