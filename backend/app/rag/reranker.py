"""Optional cross-encoder reranker (off unless RERANKER_MODEL is set).

Jha et al. (CMU, 2026) rerank fused candidates with MedCPT, an English
biomedical cross-encoder. SakhiSahay also serves Hindi and Hinglish, so the
model is configurable and its effect is measured per language in the
retrieval evaluation rather than assumed.
"""

from __future__ import annotations

import logging
import threading
from functools import lru_cache

log = logging.getLogger("sakhisahay.reranker")


class Reranker:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import CrossEncoder

        log.info("loading reranker %s", model_name)
        self.model_name = model_name
        self._model = CrossEncoder(model_name, device="cpu", max_length=512)
        self._lock = threading.Lock()

    def scores(self, query: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        with self._lock:
            out = self._model.predict([(query, t) for t in texts], show_progress_bar=False)
        return [float(s) for s in out]


@lru_cache
def get_reranker(model_name: str) -> Reranker:
    return Reranker(model_name)
