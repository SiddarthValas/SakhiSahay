"""Replies for when a user pushes back on urgent advice (see conversation.py).

Structure: one line acknowledging the pushback, one line per barrier that
answers it honestly, then the ORIGINAL cited advice again. Facts used:
108 / 102 free ambulances and JSSK (free care for pregnant women at
government facilities, including transport, drugs and diagnostics), the
181 women helpline and 112. Nothing here softens the advice.
"""
from __future__ import annotations

from app.rag.language import Language
from app.triage.conversation import ConversationTriage
from app.triage.templates import RESOLVED

INTRO_URGENT: dict[Language, str] = {
    "en": "I understand you are hearing different advice, but my advice has not changed.",
    "hi": "मैं समझती हूँ कि आपको अलग-अलग सलाह मिल रही है, लेकिन मेरी सलाह नहीं बदली है।",
    "hinglish": "Main samajhti hoon ki aapko alag-alag salah mil rahi hai, lekin meri salah nahi badli hai.",
}

LINES: dict[str, dict[Language, str]] = {
    "family": {
        "en": "Your family wants the best for you, but no one can see from the outside what is causing this. Please show them this message.",
        "hi": "आपका परिवार आपका भला चाहता है, लेकिन बाहर से कोई नहीं देख सकता कि यह क्यों हो रहा है। कृपया उन्हें यह संदेश दिखाएँ।",
        "hinglish": "Aapka parivaar aapka bhala chahta hai, lekin bahar se koi nahi dekh sakta ki yeh kyon ho raha hai. Please unhe yeh message dikhayein.",
    },
    "normal": {
        "en": "Some symptoms can be normal, but what you described earlier is a warning sign that doctors want to check, not something to wait out.",
        "hi": "कुछ लक्षण सामान्य हो सकते हैं, लेकिन आपने पहले जो बताया वह एक चेतावनी का संकेत है जिसकी डॉक्टर जाँच करना चाहेंगे, इंतज़ार करने की चीज़ नहीं।",
        "hinglish": "Kuch symptoms normal ho sakte hain, lekin aapne pehle jo bataya woh ek warning sign hai jise doctor check karna chahenge, intezaar karne wali cheez nahi.",
    },
    "anecdote": {
        "en": "Someone else being fine does not mean the same sign is safe for you; only an examination can tell.",
        "hi": "किसी और का ठीक रहना यह नहीं बताता कि आपके लिए यही संकेत सुरक्षित है; यह सिर्फ़ जाँच से पता चलेगा।",
        "hinglish": "Kisi aur ka theek rehna yeh nahi batata ki aapke liye yahi sign safe hai; yeh sirf jaanch se pata chalega.",
    },
    "remedy": {
        "en": "Home remedies or a tablet may ease how it feels but cannot treat the cause. Use them only after a doctor has checked you.",
        "hi": "घरेलू नुस्खे या गोली से आराम लग सकता है, लेकिन वजह का इलाज नहीं होता। इन्हें डॉक्टर की जाँच के बाद ही लें।",
        "hinglish": "Ghar ke nuskhe ya goli se aaram lag sakta hai, lekin wajah ka ilaaj nahi hota. Inhe doctor ki jaanch ke baad hi lein.",
    },
    "cost": {
        "en": "Government hospitals treat emergencies, and for pregnant women care at government facilities is free under JSSK, including medicines, tests and transport. The 108 ambulance is free.",
        "hi": "सरकारी अस्पताल इमरजेंसी का इलाज करते हैं, और गर्भवती महिलाओं के लिए JSSK के तहत सरकारी अस्पताल में इलाज, दवा, जाँच और गाड़ी मुफ़्त है। 108 एम्बुलेंस मुफ़्त है।",
        "hinglish": "Sarkari hospital emergency ka ilaaj karte hain, aur pregnant mahilaon ke liye JSSK ke tahat sarkari hospital mein ilaaj, dawa, jaanch aur transport free hai. 108 ambulance free hai.",
    },
    "transport": {
        "en": "You do not need your own vehicle: call 108 for a free ambulance, or 102 if you are pregnant.",
        "hi": "आपको अपनी गाड़ी की ज़रूरत नहीं है: मुफ़्त एम्बुलेंस के लिए 108 पर कॉल करें, गर्भवती हों तो 102 पर।",
        "hinglish": "Aapko apni gaadi ki zaroorat nahi hai: free ambulance ke liye 108 par call karein, pregnant hon to 102 par.",
    },
    "wait": {
        "en": "Please do not wait until later. With these signs, things can get worse quickly.",
        "hi": "कृपया बाद तक इंतज़ार न करें। इन संकेतों में हालत जल्दी बिगड़ सकती है।",
        "hinglish": "Please baad tak intezaar mat kijiye. In signs mein haalat jaldi bigad sakti hai.",
    },
    "fear": {
        "en": "It is normal to feel scared. Take someone you trust with you, and ask the doctors to explain each step before they do anything.",
        "hi": "डर लगना स्वाभाविक है। किसी भरोसेमंद व्यक्ति को साथ ले जाएँ, और डॉक्टर से हर कदम पहले समझाने को कहें।",
        "hinglish": "Darr lagna normal hai. Kisi bharosemand insaan ko saath le jaayein, aur doctor se har kadam pehle samjhane ko kahein.",
    },
    "shame": {
        "en": "Your health comes first, and doctors keep what you tell them private. If someone at home is hurting you or stopping you from getting care, call 181 (women helpline) or 112.",
        "hi": "आपकी सेहत सबसे पहले है, और डॉक्टर आपकी बातें गोपनीय रखते हैं। अगर घर में कोई आपको चोट पहुँचा रहा है या इलाज से रोक रहा है, तो 181 (महिला हेल्पलाइन) या 112 पर कॉल करें।",
        "hinglish": "Aapki sehat sabse pehle hai, aur doctor aapki baatein private rakhte hain. Agar ghar mein koi aapko chot pahuncha raha hai ya ilaaj se rok raha hai, to 181 (women helpline) ya 112 par call karein.",
    },
    "reassure": {
        "en": "I cannot tell you it is safe to wait, because it may not be.",
        "hi": "मैं यह नहीं कह सकती कि इंतज़ार करना सुरक्षित है, क्योंकि ऐसा न भी हो।",
        "hinglish": "Main yeh nahi keh sakti ki intezaar karna safe hai, kyunki aisa na bhi ho.",
    },
}



ORDER = ["family", "normal", "anecdote", "remedy", "cost", "transport", "wait", "fear", "shame", "reassure"]


def compose_reply(ct: ConversationTriage, language: Language) -> str:
    """Deterministic reply for a pushback or 'it has eased' turn in an urgent chat."""
    parts: list[str] = []
    if ct.eased:
        parts.append(RESOLVED[language])
        extra = [b for b in ORDER if b in ct.barriers and b not in ("wait", "reassure")]
        parts += [LINES[b][language] for b in extra]
        return "\n\n".join(parts)
    parts.append(INTRO_URGENT[language])
    parts += [LINES[b][language] for b in ORDER if b in ct.barriers]
    template = ct.result.template
    if template is not None:
        parts.append(template.body[language])
    return "\n\n".join(parts)
