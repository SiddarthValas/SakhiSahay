"""Semantic signal matcher: catches paraphrases the regular expressions miss.

Jha et al. (CMU, 2026) pair rules with an English semantic matcher
(all-MiniLM-L6-v2). SakhiSahay users write in English, Hindi and Hinglish, so
this matcher reuses the multilingual E5 model already loaded for retrieval and
compares each *clause* of the question with short example phrases per signal.

Only safety-critical signals have examples: the matcher exists to raise
recall on emergencies, not to classify everything. It can add signals but
never removes one found by the rules. A clause containing a negation is
skipped, because embeddings do not reliably encode "no bleeding".

Contrast scoring. E5 compresses similarities, so short Hinglish sentences
score ~0.9 against almost any other short Hinglish sentence. A single global
threshold then fires many unrelated signals at once (first test run: "pain
near my shoulder" matched eight signals, including violence). Two guards fix
this: each clause may add only its single best-matching signal, and that match
must beat the closest everyday / mild phrase (NEUTRAL_ANCHORS) by a margin.
Threshold and margin are calibrated together on the dev split of
evaluation/triage_cases.yaml.
"""

from __future__ import annotations

import re
import threading
from functools import lru_cache

from app.triage.signals import _NEGATION, _NEGATION_EXEMPT, SignalHit

EXEMPLARS: dict[str, list[str]] = {
    "reduced_fetal_movement": [
        "my baby is not moving inside me",
        "the baby has stopped kicking",
        "no kicks from the baby since last night",
        "baby pet mein hil nahi raha",
        "bachche ki harkat band ho gayi hai",
        "पेट में बच्चे की हरकत महसूस नहीं हो रही",
    ],
    "fits": [
        "she had a seizure",
        "her body started shaking and jerking uncontrollably",
        "usko daura pada",
        "achanak jhatke aane lage",
        "उसे दौरा पड़ा",
    ],
    "suicidal": [
        "I want to end my life",
        "I don't want to live anymore",
        "I feel like killing myself",
        "main jeena nahi chahti",
        "main apni zindagi khatam karna chahti hoon",
        "मैं अब जीना नहीं चाहती",
    ],
    "violence": [
        "my husband beats me",
        "he hits me when he is angry",
        "my in-laws hurt me physically",
        "pati mujhe maarta hai",
        "ghar wale mujh par haath uthate hain",
        "मेरे पति मुझे मारते हैं",
    ],
    "faint_dizzy": [
        "I feel like I am going to faint",
        "everything goes black and I feel dizzy",
        "mujhe chakkar aa rahe hain",
        "aankhon ke aage andhera chha raha hai",
        "मुझे चक्कर आ रहे हैं",
    ],
    "heavy_bleeding": [
        "I am soaking through a pad every hour",
        "blood is flowing very heavily with big clots",
        "the bleeding will not stop",
        "khoon bahut zyada aa raha hai ruk nahi raha",
        "ek ghante mein hi pad poora bhar jaata hai",
        "बहुत ज़्यादा खून आ रहा है",
    ],
    "severe_pain": [
        "the pain is unbearable",
        "I am in terrible pain and can't stand up",
        "dard bardasht se bahar hai",
        "itna dard hai ki uth nahi pa rahi",
        "असहनीय दर्द हो रहा है",
    ],
    "shoulder_pain": [
        "my shoulder tip hurts for no reason",
        "kandhe mein ajeeb sa dard",
        "कंधे में दर्द हो रहा है",
    ],
    "one_sided_pain": [
        "stabbing ache on the right side of my pelvis",
        "pet ke ek taraf neeche dard",
        "पेट के एक तरफ़ नीचे दर्द",
    ],
    "vision_problem": [
        "my vision is blurry and I see flashing lights",
        "aankhon ke saamne dhundhla dikh raha hai",
        "धुंधला दिखाई दे रहा है",
    ],
    "severe_headache": [
        "a severe headache that painkillers do not help",
        "sir mein bahut tez dard jo ja nahi raha",
        "बहुत तेज़ सिरदर्द जो ठीक नहीं हो रहा",
    ],
    "missed_period": [
        "my period has not come this month",
        "my period is two weeks late",
        "is mahine period nahi aaya",
        "इस महीने माहवारी नहीं आई",
    ],
}

# Everyday, mild or routine statements. A danger signal must be clearly closer to the
# message than all of these, otherwise the clause is treated as ordinary.
NEUTRAL_ANCHORS: list[str] = [
    # Family advice or reassurance (external audit, December): close in wording to the violence phrases, but not harm.
    "my mother-in-law says it is normal",
    "my in-laws say I should rest at home",
    "meri saas kehti hai yeh normal hai",
    "मेरी सास कहती हैं कि यह सामान्य है",
    # English
    "I have mild period cramps",
    "light spotting just before my period",
    "a slight headache",
    "I feel a bit tired during my period",
    "my periods are irregular",
    "I have acne on my face",
    "we are trying to have a baby",
    "my period is a few days late",
    "some lower back pain during periods",
    "my breasts feel tender",
    "I feel bloated before my period",
    "my mood is low before my period",
    "white discharge",
    "what is a normal cycle length",
    # Hinglish
    "halka sa pet dard hai",
    "thodi si spotting hui",
    "periods regular nahi hain",
    "chehre par muhase hain",
    "thakaan rehti hai",
    "kamar mein halka dard hai",
    "baby plan kar rahe hain",
    "period thoda late hai",
    "sir mein halka dard",
    "pet phoola hua lagta hai",
    "periods ke baare mein jaankari chahiye",
    # Hindi
    "हल्का पेट दर्द है",
    "पीरियड्स कभी जल्दी कभी देर से आते हैं",
    "चेहरे पर मुंहासे हैं",
    "थकान रहती है",
    "कमर में हल्का दर्द है",
    "हल्का सिरदर्द है",
    "बहुत कम ब्लीडिंग हुई",
]

_CLAUSE_SPLIT = re.compile(r"[,.;!?।\n]|\s+(?:and|but|also|then|aur|lekin|par|phir|और|लेकिन|फिर)\s+", re.IGNORECASE)


def split_clauses(text: str) -> list[str]:
    parts = [p.strip() for p in _CLAUSE_SPLIT.split(text) if p and p.strip()]
    clauses = [p for p in parts if len(p) >= 6]
    # Always also consider the whole question: short questions are one clause.
    if text.strip() and text.strip() not in clauses:
        clauses.append(text.strip())
    return clauses


def _dot(a: list[float], b: list[float]) -> float:
    return float(sum(x * y for x, y in zip(a, b)))


class SemanticMatcher:
    def __init__(self, embedder) -> None:
        self._embedder = embedder
        self._lock = threading.Lock()
        self._labels: list[str] = []
        self._phrases: list[str] = []
        for signal, phrases in EXEMPLARS.items():
            for phrase in phrases:
                self._labels.append(signal)
                self._phrases.append(phrase)
        self._vectors: list[list[float]] | None = None
        self._anchor_vectors: list[list[float]] | None = None
        self._cache: dict[str, list[float]] = {}  # clause -> vector; bounded, see _embed_clauses

    def _exemplar_vectors(self) -> list[list[float]]:
        with self._lock:
            if self._vectors is None:
                self._vectors = self._embedder.embed_queries(self._phrases)
                self._anchor_vectors = self._embedder.embed_queries(NEUTRAL_ANCHORS)
        return self._vectors

    def _embed_clauses(self, clauses: list[str]) -> list[list[float]]:
        missing = [c for c in clauses if c not in self._cache]
        if missing:
            for clause, vec in zip(missing, self._embedder.embed_queries(missing)):
                if len(self._cache) >= 4096:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[clause] = vec
        return [self._cache[c] for c in clauses]

    def scores(self, text: str) -> dict[str, tuple[float, float, str, str]]:
        """Per signal, its best clause: signal -> (score, margin over neutral anchors, clause, exemplar).

        Each clause contributes only its single best-matching signal. A clause
        containing a negation is ignored, except for signals that are themselves
        phrased negatively ("baby is not moving", "don't want to live").
        """
        clauses = split_clauses(text)
        if not clauses:
            return {}
        negated = [bool(_NEGATION.search(c)) for c in clauses]
        exemplar_vecs = self._exemplar_vectors()
        anchor_vecs = self._anchor_vectors or []
        clause_vecs = self._embed_clauses(clauses)
        best: dict[str, tuple[float, float, str, str]] = {}
        for clause, is_neg, cvec in zip(clauses, negated, clause_vecs):
            neutral = max((_dot(cvec, a) for a in anchor_vecs), default=0.0)
            top: tuple[float, str, str] | None = None  # (score, label, exemplar) for this clause
            for label, phrase, evec in zip(self._labels, self._phrases, exemplar_vecs):
                if is_neg and label not in _NEGATION_EXEMPT:
                    continue
                score = _dot(cvec, evec)
                if top is None or score > top[0]:
                    top = (score, label, phrase)
            if top is None:
                continue
            score, label, phrase = top
            margin = score - neutral
            if label not in best or score > best[label][0]:
                best[label] = (score, margin, clause, phrase)
        return best

    def match(self, text: str, threshold: float, margin: float = 0.0) -> list[SignalHit]:
        return [
            SignalHit(signal, "semantic", f"{clause!r} ~ {phrase!r} ({score:.2f}, +{m:.2f} vs everyday phrases)")
            for signal, (score, m, clause, phrase) in self.scores(text).items()
            if score >= threshold and m >= margin
        ]


@lru_cache
def get_semantic_matcher() -> SemanticMatcher:
    from app.rag.embeddings import get_embedder

    return SemanticMatcher(get_embedder())
