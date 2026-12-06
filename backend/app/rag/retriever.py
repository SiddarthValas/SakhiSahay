"""Retrieval: dense (multilingual E5) or hybrid (dense + BM25 + optional reranker).

Hybrid design follows Jha et al., "Developing and evaluating a chatbot to
support maternal health care" (CMU, 2026): dense multilingual E5 and BM25
rankings fused with Reciprocal Rank Fusion, then optionally reranked.

Relevance gate: the decision "is there enough evidence to answer at all?"
stays on the best dense cosine score, because the per-language gates were
calibrated on that score (see config.py). Hybrid changes which passages are
returned and in what order, not whether the system answers.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import get_settings
from app.rag.embeddings import get_embedder
from app.rag.vector_store import ScoredChunk, get_vector_store

log = logging.getLogger("sakhisahay.retriever")

MAX_CHUNKS_PER_SOURCE = 2
# In hybrid mode a lexical-only match is dropped if its dense similarity is far
# below the gate: it shares words with the question but not its meaning.
HYBRID_FLOOR_MARGIN = 0.05


@dataclass
class RetrievalResult:
    chunks: list[ScoredChunk]  # passed the relevance gate, diversified by source
    weak: list[ScoredChunk]  # below the gate; shown only as "possibly related"
    best_score: float | None
    min_score: float
    method: str = "dense"  # dense | hybrid | hybrid+rerank


def _diversify(chunks: list[ScoredChunk], limit: int) -> list[ScoredChunk]:
    per_source: dict[str, int] = {}
    kept: list[ScoredChunk] = []
    for chunk in chunks:
        sid = chunk.payload.source_id
        if per_source.get(sid, 0) >= MAX_CHUNKS_PER_SOURCE:
            continue
        per_source[sid] = per_source.get(sid, 0) + 1
        kept.append(chunk)
        if len(kept) >= limit:
            break
    return kept


def evidence_strength(best_score: float | None, min_score: float) -> str:
    """Coarse, explainable label shown to users: how far above the gate the best match sits."""
    if best_score is None or best_score < min_score:
        return "none"
    if best_score >= min_score + 0.06:
        return "strong"
    if best_score >= min_score + 0.02:
        return "moderate"
    return "weak"


def rrf_fuse(rankings: list[list[str]], k: int = 60) -> dict[str, float]:
    """Reciprocal Rank Fusion (Cormack et al., 2009): score(d) = sum over rankings of 1 / (k + rank)."""
    fused: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + rank)
    return fused


def _dot(a: list[float], b: list[float]) -> float:
    return float(sum(x * y for x, y in zip(a, b)))


def _hybrid_rank(
    question: str,
    vector: list[float],
    dense: list[ScoredChunk],
    candidates: int,
    min_score: float,
    rrf_k: int,
    language: str = "en",
    query_expansion: str | None = None,
) -> list[ScoredChunk]:
    from app.rag.lexical import get_lexical_index

    index = get_lexical_index()
    keyword_query = question
    if language != "en" and get_settings().retrieval_glossary_enabled:
        from app.rag.glossary import english_bridge

        bridge = english_bridge(question)
        parts = [question]
        if bridge:
            parts.append(bridge)
        if query_expansion:
            parts.append(query_expansion)
        keyword_query = " ".join(parts)
    lexical = index.search(keyword_query, top_k=candidates)

    by_id: dict[str, ScoredChunk] = {c.payload.chunk_id: c for c in dense}
    for hit in lexical:
        cid = hit.payload.chunk_id
        if cid in by_id:
            continue
        # Give lexical-only hits their true dense similarity so scores shown to users stay comparable.
        score = _dot(vector, hit.vector) if hit.vector else 0.0
        if score < min_score - HYBRID_FLOOR_MARGIN:
            continue
        by_id[cid] = ScoredChunk(score=score, payload=hit.payload)

    fused = rrf_fuse(
        [[c.payload.chunk_id for c in dense], [h.payload.chunk_id for h in lexical if h.payload.chunk_id in by_id]],
        k=rrf_k,
    )
    return sorted((by_id[cid] for cid in fused), key=lambda c: fused[c.payload.chunk_id], reverse=True)


def _rerank(question: str, ranked: list[ScoredChunk], model_name: str, candidates: int) -> list[ScoredChunk]:
    from app.rag.reranker import get_reranker

    head, tail = ranked[:candidates], ranked[candidates:]
    scores = get_reranker(model_name).scores(question, [c.payload.text for c in head])
    order = sorted(range(len(head)), key=lambda i: scores[i], reverse=True)
    return [head[i] for i in order] + tail


def retrieve(
    question: str,
    top_k: int | None = None,
    min_score: float | None = None,
    language: str = "en",
    mode: str | None = None,
    reranker_model: str | None = None,
    query_expansion: str | None = None,
) -> RetrievalResult:
    """mode / reranker_model override the settings (used by the evaluation to compare configurations)."""
    settings = get_settings()
    top_k = top_k or settings.retrieval_top_k
    min_score = settings.gate_for_language(language) if min_score is None else min_score
    mode = mode or settings.retrieval_mode
    reranker_model = settings.reranker_model if reranker_model is None else reranker_model
    candidates = max(top_k * 3, settings.rerank_candidates)

    vector = get_embedder().embed_query(question)
    # Over-fetch so that per-source diversification still fills top_k.
    dense = get_vector_store().search(vector, top_k=candidates)
    dense.sort(key=lambda c: c.score, reverse=True)
    best = dense[0].score if dense else None

    if best is None or best < min_score:
        weak = _diversify(dense, 2)
        log.info("no passage above gate %.2f (best=%s)", min_score, f"{best:.3f}" if best else "n/a")
        return RetrievalResult(chunks=[], weak=weak, best_score=best, min_score=min_score, method=mode)

    if mode == "hybrid":
        ranked = _hybrid_rank(question, vector, dense, candidates, min_score, settings.rrf_k, language, query_expansion)
        method = "hybrid"
        if reranker_model:
            ranked = _rerank(question, ranked, reranker_model, settings.rerank_candidates)
            method = "hybrid+rerank"
    else:
        ranked = [c for c in dense if c.score >= min_score]
        method = "dense"

    strong = _diversify(ranked, top_k)
    log.info("%s: %d candidates, %d returned (gate %.2f, best=%.3f)", method, len(ranked), len(strong), min_score, best)
    return RetrievalResult(chunks=strong, weak=[], best_score=best, min_score=min_score, method=method)
