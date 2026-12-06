"""Indian guidelines shown beside routine answers on their topic.

The ICMR-NIN Dietary Guidelines for Indians (2024) and the FOGSI Focus PCOS lifestyle practice points are the
Indian references a reader would expect. Both bodies allowed their use in this major project, including the public
demo, provided it is not sold (December 2026). They are indexed on the machine that runs the backend (their text is
kept off the public repository; see app/knowledge/curate_local.py), so answers can cite them. This module adds a
link to the original beside routine answers on their topic, unless the answer already cites it.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Reading:
    id: str
    title: str
    publisher: str
    url: str
    topic: str
    why: str
    terms: str


READINGS = [
    Reading(
        id="icmr-nin-dietary-guidelines-2024",
        title="Dietary Guidelines for Indians (2024)",
        publisher="ICMR-National Institute of Nutrition, Hyderabad",
        url="https://www.nin.res.in/dietaryguidelines/pdfjs/locale/DGI24thJune2024fin.pdf",
        topic="Diet and nutrition, including pregnancy, breastfeeding, iron and weight",
        why="India's official dietary guidelines, with Indian foods and portion sizes",
        terms="Used with ICMR-NIN's permission for this project (non-commercial); the text is not redistributed.",
    ),
    Reading(
        id="fogsi-pcos-lifestyle-2024",
        title="FOGSI Focus: PCOS and Lifestyle Modification (practice points)",
        publisher="Federation of Obstetric and Gynaecological Societies of India (FOGSI)",
        url="https://www.fogsi.org/wp-content/uploads/2024/11/Fogsi-Focus-PCOS-Practice-Points_PCOS-and-Lifestyle-Modification.pdf",
        topic="PCOS: diet, exercise, sleep and stress",
        why="Practice points from India's gynaecologists' federation; written for doctors",
        terms="Used with FOGSI's permission for this project (non-commercial); the text is not redistributed.",
    ),
]

_TOPICS: dict[str, re.Pattern] = {
    "fogsi-pcos-lifestyle-2024": re.compile(
        r"\b(pcos|pcod|polycystic|poly ?cystic)\b|पीसीओएस|पीसीओडी|पॉलीसिस्टिक", re.I),
    "icmr-nin-dietary-guidelines-2024": re.compile(
        r"\b(diet|diets|food|foods|nutrition|nutrient|eat|eating|meal|iron|anaemia|anemia|haemoglobin|hemoglobin|"
        r"protein|calcium|vitamin|weight|obesity|salt|sugar|khana|khaana|aahar|ahaar|bhojan|khoon ki kami|"
        r"breastfeed\w*|breast ?milk)\b|आहार|खाना|भोजन|पोषण|आयरन|खून की कमी|एनीमिया|प्रोटीन|वजन|स्तनपान", re.I),
}
_SKIP_MODES = {"triage_template"}


def all_readings() -> list[dict]:
    return [asdict(r) for r in READINGS]


def readings_for(question: str, mode: str, triage_level: str | None) -> list[dict]:
    """Links for a routine answer whose question is on a reading's topic; none for urgent replies."""
    if mode in _SKIP_MODES or triage_level in ("SAME_DAY", "EMERGENCY_NOW"):
        return []
    return [asdict(r) for r in READINGS if _TOPICS[r.id].search(question or "")]
