"""BM25 lexical index over the knowledge chunks.

Dense multilingual embeddings are good at paraphrases and cross-lingual
matches but weak on exact terms (drug names, acronyms such as "PCOS",
"IUD", "PMS"). BM25 is the opposite. Hybrid retrieval fuses both rankings
(see retriever.py), following the design in Jha et al., "Developing and
evaluating a chatbot to support maternal health care" (CMU, 2026).

The corpus is small (a few hundred chunks), so the index is built in memory
from the vector store on first use. Pure Python: no extra dependency.
"""

from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from app.rag.vector_store import ChunkPayload, get_vector_store

log = logging.getLogger("sakhisahay.lexical")

# Latin words or runs of Devanagari (the range includes vowel signs, so Hindi words stay whole).
_TOKEN_RE = re.compile(r"[a-z0-9]+|[ऀ-ॿ]+")

# Function words in English and romanised Hindi that carry no retrieval signal.
STOPWORDS = frozenset(
    """
    a an the and or of to in on at for with by from as is are was were be been being it its this that these those
    i me my we our you your he she her his they them their what which who whom how why when where do does did can
    could should would will shall may might must have has had not no so if than then there here about into over
    any some such very also just more most other only own same too
    hai hain ho hota hoti hote tha thi the kya kyu kyun kaise kab kahan kaun mein me main mai mujhe mera meri mere
    ka ki ke ko se par pe aur ya bhi to toh ek yeh ye woh wo kuch koi agar lekin nahi na hoga hogi raha rahi rahe
    """.split()
)


def tokenize(text: str) -> list[str]:
    tokens = []
    for tok in _TOKEN_RE.findall(text.lower()):
        if tok in STOPWORDS:
            continue
        # Minimal English plural folding: periods -> period, symptoms -> symptom.
        if len(tok) > 4 and tok.isascii() and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]
        tokens.append(tok)
    return tokens


@dataclass
class LexicalHit:
    payload: ChunkPayload
    vector: list[float] | None
    score: float


class BM25Index:
    """Okapi BM25 (k1=1.5, b=0.75), the standard parameterisation."""

    def __init__(
        self,
        payloads: list[ChunkPayload],
        vectors: list[list[float] | None] | None = None,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.payloads = payloads
        self.vectors = vectors or [None] * len(payloads)
        self.k1 = k1
        self.b = b
        self._tf: list[Counter[str]] = []
        self._len: list[int] = []
        df: Counter[str] = Counter()
        for p in payloads:
            # Title and section help exact-term matches ("PCOS", "Endometriosis").
            toks = tokenize(f"{p.title} {p.section or ''} {p.text}")
            tf = Counter(toks)
            self._tf.append(tf)
            self._len.append(len(toks))
            df.update(tf.keys())
        n = len(payloads)
        self._avgdl = (sum(self._len) / n) if n else 0.0
        # BM25+ style non-negative idf.
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.by_chunk_id = {p.chunk_id: i for i, p in enumerate(payloads)}

    def __len__(self) -> int:
        return len(self.payloads)

    def score(self, query_tokens: list[str], i: int) -> float:
        tf = self._tf[i]
        dl = self._len[i]
        total = 0.0
        for t in query_tokens:
            f = tf.get(t)
            if not f:
                continue
            idf = self._idf.get(t, 0.0)
            denom = f + self.k1 * (1 - self.b + self.b * dl / (self._avgdl or 1))
            total += idf * f * (self.k1 + 1) / denom
        return total

    def search(self, query: str, top_k: int) -> list[LexicalHit]:
        q = tokenize(query)
        if not q or not self.payloads:
            return []
        scored = [(self.score(q, i), i) for i in range(len(self.payloads))]
        scored = [s for s in scored if s[0] > 0]
        scored.sort(key=lambda s: s[0], reverse=True)
        return [LexicalHit(self.payloads[i], self.vectors[i], s) for s, i in scored[:top_k]]

    def vector_for(self, chunk_id: str) -> list[float] | None:
        i = self.by_chunk_id.get(chunk_id)
        return None if i is None else self.vectors[i]


@lru_cache
def get_lexical_index() -> BM25Index:
    payloads, vectors = get_vector_store().all_chunks()
    log.info("built BM25 index over %d chunks", len(payloads))
    return BM25Index(payloads, vectors)


def reset_lexical_index() -> None:
    """Call after re-ingestion in the same process (tests, notebooks)."""
    get_lexical_index.cache_clear()
