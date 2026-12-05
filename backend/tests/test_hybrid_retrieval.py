"""Hybrid retrieval: tokenizer, BM25, Reciprocal Rank Fusion, retrieve() wiring, reranking.

No embedding model is downloaded: the embedder and vector store are replaced
by small fakes, except for the Qdrant round-trip test, which uses the real
embedded store in the throw-away test directory.
"""

from __future__ import annotations

import math

import pytest

from app.rag import retriever as retriever_mod
from app.rag.lexical import BM25Index, tokenize
from app.rag.retriever import HYBRID_FLOOR_MARGIN, retrieve, rrf_fuse
from app.rag.vector_store import ChunkPayload, ScoredChunk, VectorStore


def _payload(cid: str, text: str, source: str | None = None, title: str = "T") -> ChunkPayload:
    return ChunkPayload(
        chunk_id=cid,
        source_id=source or cid.split("::")[0],
        title=title,
        publisher="NHS",
        url=f"https://www.nhs.uk/{cid}",
        doc_type="health_a_z",
        topic="menstrual_health",
        section=None,
        language="en",
        published_date=None,
        updated_date=None,
        accessed_date="2026-10-11",
        license_note=None,
        text=text,
    )


def _unit(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


# ---- tokenizer ---------------------------------------------------------------


def test_tokenize_drops_stopwords_and_folds_plurals():
    assert tokenize("What are the symptoms of periods?") == ["symptom", "period"]
    assert tokenize("PCOS kya hai aur iske symptoms kya hain") == ["pcos", "iske", "symptom"]
    assert "class" in tokenize("class")  # -ss is not a plural


def test_tokenize_keeps_devanagari_words_whole():
    assert tokenize("माहवारी में दर्द") == ["माहवारी", "में", "दर्द"]


# ---- BM25 --------------------------------------------------------------------


def test_bm25_ranks_exact_term_match_first():
    index = BM25Index(
        [
            _payload("a::000", "Periods usually last between 2 and 7 days."),
            _payload("b::000", "An IUD is a small device placed in the womb for contraception."),
            _payload("c::000", "Heavy periods can be treated with medicines."),
        ]
    )
    hits = index.search("Is an IUD safe?", top_k=3)
    assert hits[0].payload.chunk_id == "b::000"
    assert all(h.payload.chunk_id != "a::000" for h in hits)  # no shared terms -> not returned


def test_bm25_empty_query_or_index():
    assert BM25Index([]).search("pcos", 5) == []
    assert BM25Index([_payload("a::000", "text")]).search("what is the", 5) == []


# ---- RRF ---------------------------------------------------------------------


def test_rrf_rewards_documents_ranked_by_both_lists():
    fused = rrf_fuse([["a", "b", "c"], ["c", "d"]], k=60)
    assert fused["c"] == pytest.approx(1 / 63 + 1 / 61)
    assert fused["a"] == pytest.approx(1 / 61)
    assert max(fused, key=fused.get) == "c"  # in both lists beats first-in-one-list


# ---- retrieve() wiring with fakes ----------------------------------------------

Q = _unit([1.0, 0.0, 0.0])
A = _payload("nhs-periods-overview::000", "Periods are part of the menstrual cycle.")
B = _payload("nhs-pms::000", "PMS symptoms include mood swings and bloating.")
C = _payload("who-family-planning::004", "An IUD (coil) is a long-acting contraceptive.")
D = _payload("unrelated::000", "IUD IUD IUD placement anatomy diagram.")
VECTORS = {
    A.chunk_id: _unit([0.95, 0.31, 0.0]),  # cos ~0.95
    B.chunk_id: _unit([0.90, 0.44, 0.0]),  # cos ~0.90
    C.chunk_id: _unit([0.87, 0.0, 0.49]),  # cos ~0.87, not in the dense top-2
    D.chunk_id: _unit([0.30, 0.0, 0.95]),  # cos ~0.30, lexically strong but off-meaning
}


class FakeEmbedder:
    def embed_query(self, text: str) -> list[float]:
        return Q


class FakeStore:
    def __init__(self, dense_limit: int = 2, scale: float = 1.0) -> None:
        self.dense_limit = dense_limit
        self.scale = scale

    def search(self, vector, top_k, topic=None):
        ranked = sorted(VECTORS.items(), key=lambda kv: -sum(x * y for x, y in zip(vector, kv[1])))
        payloads = {p.chunk_id: p for p in (A, B, C, D)}
        out = [
            ScoredChunk(score=self.scale * sum(x * y for x, y in zip(vector, v)), payload=payloads[cid])
            for cid, v in ranked[: self.dense_limit]
        ]
        return out


@pytest.fixture
def fakes(monkeypatch):
    index = BM25Index([A, B, C, D], [VECTORS[p.chunk_id] for p in (A, B, C, D)])
    store = FakeStore()
    monkeypatch.setattr(retriever_mod, "get_embedder", lambda: FakeEmbedder())
    monkeypatch.setattr(retriever_mod, "get_vector_store", lambda: store)
    monkeypatch.setattr("app.rag.lexical.get_lexical_index", lambda: index)
    return store


def test_dense_mode_misses_lexical_only_passage(fakes):
    result = retrieve("Is an IUD safe for me?", min_score=0.83, mode="dense", reranker_model="")
    ids = [c.payload.chunk_id for c in result.chunks]
    assert result.method == "dense"
    assert C.chunk_id not in ids


def test_hybrid_mode_adds_lexical_match_with_its_dense_score(fakes):
    result = retrieve("Is an IUD safe for me?", min_score=0.83, mode="hybrid", reranker_model="")
    ids = [c.payload.chunk_id for c in result.chunks]
    assert result.method == "hybrid"
    assert C.chunk_id in ids
    c_chunk = next(c for c in result.chunks if c.payload.chunk_id == C.chunk_id)
    assert c_chunk.score == pytest.approx(sum(x * y for x, y in zip(Q, VECTORS[C.chunk_id])))


def test_hybrid_drops_lexical_match_far_below_gate(fakes):
    result = retrieve("IUD placement diagram", min_score=0.83, mode="hybrid", reranker_model="")
    assert D.chunk_id not in [c.payload.chunk_id for c in result.chunks]
    assert 0.30 < 0.83 - HYBRID_FLOOR_MARGIN  # D's cosine is well under the floor


def test_gate_unchanged_by_hybrid(fakes):
    fakes.scale = 0.5  # every dense score now below the gate
    for mode in ("dense", "hybrid"):
        result = retrieve("Is an IUD safe?", min_score=0.83, mode=mode, reranker_model="")
        assert result.chunks == []
        assert result.weak, "weak matches are still offered as 'possibly related'"


def test_reranker_reorders_candidates(fakes, monkeypatch):
    class FakeReranker:
        def scores(self, query, texts):
            return [10.0 if "IUD" in t else 0.0 for t in texts]

    monkeypatch.setattr("app.rag.reranker.get_reranker", lambda name: FakeReranker())
    result = retrieve("Is an IUD safe?", min_score=0.83, mode="hybrid", reranker_model="fake/reranker")
    assert result.method == "hybrid+rerank"
    assert result.chunks[0].payload.chunk_id == C.chunk_id


# ---- Qdrant round trip (real embedded store) --------------------------------------


def test_vector_store_all_chunks_round_trip():
    store = VectorStore()
    store.collection = "test_all_chunks"
    store.ensure_collection(3, recreate=True)
    payloads = [_payload("z::001", "second"), _payload("z::000", "first")]
    store.upsert(payloads, [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    got_payloads, got_vectors = store.all_chunks()
    assert [p.chunk_id for p in got_payloads] == ["z::000", "z::001"]
    assert got_vectors[0] == pytest.approx([0.0, 1.0, 0.0])
    store.client.delete_collection("test_all_chunks")
