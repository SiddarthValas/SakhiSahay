"""India-facing service instructions. Preserve the publisher's original at its URL."""
import re
import unicodedata

INDIA_EMERGENCY = "112"
INDIA_SOURCE = "https://www.mha.gov.in/emergency-response-support-system-erss"
_FOREIGN_SERVICE = re.compile(r"(?<!\d)(?<!\d,)(?:999|911|111|000)(?!\d|,\d)|\b(?:nine[ -]one[ -]one|nine[ -]nine[ -]nine|triple (?:nine|zero))\b", re.I)


def foreign_contact(text: str) -> bool:
    normalized = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    return bool(_FOREIGN_SERVICE.search(normalized))


def india_contact_note(language: str) -> str:
    message = {
        "en": "Emergency in India? Call {number}. For urgent non-emergency care, contact a local clinician or hospital.",
        "hi": "भारत में आपातकाल हो तो {number} पर कॉल करें। तुरंत सलाह के लिए स्थानीय डॉक्टर या अस्पताल से संपर्क करें।",
        "hinglish": "India mein emergency ho toh {number} call karein. Urgent medical advice ke liye local doctor ya hospital se sampark karein.",
    }[language]
    return message.format(number=INDIA_EMERGENCY)
