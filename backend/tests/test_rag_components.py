from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.knowledge.chunk import chunk_text
from app.rag.citations import validate_citations
from app.rag.language import detect_language, resolve_language
from app.rag.prompt_builder import build_prompt
from app.rag.safety import screen_question
from app.rag.vector_store import ChunkPayload, ScoredChunk


def _chunk(i: int, url: str, text: str = "evidence text") -> ScoredChunk:
    return ScoredChunk(
        score=0.9,
        payload=ChunkPayload(
            chunk_id=f"src-{i}::000",
            source_id=f"src-{i}",
            title=f"Title {i}",
            publisher="WHO",
            url=url,
            doc_type="fact_sheet",
            topic="menstrual_health",
            section="Key facts",
            language="en",
            published_date=None,
            updated_date=None,
            accessed_date="2026-10-11",
            license_note=None,
            text=text,
        ),
    )


# ---- citations ---------------------------------------------------------------


def test_invalid_markers_and_foreign_urls_are_removed():
    chunks = [_chunk(1, "https://www.who.int/a"), _chunk(2, "https://www.nhs.uk/b")]
    answer = "Cramps are common [S1]. See [S7] and https://example.com/fake plus https://www.nhs.uk/b [S2]."
    result = validate_citations(answer, chunks)
    assert result.cited_indices == [1, 2]
    assert result.removed_markers == 1
    assert result.removed_urls == 1
    assert "[S7]" not in result.text
    assert "example.com" not in result.text
    assert "https://www.nhs.uk/b" in result.text
    assert result.explicit


def test_answer_without_markers_is_flagged_not_explicit():
    result = validate_citations("Plain answer with no citations.", [_chunk(1, "https://www.who.int/a")])
    assert result.cited_indices == []
    assert result.explicit is False


def test_groq_markers_are_normalised_and_checked():
    chunks = [_chunk(1, "https://www.who.int/a"), _chunk(2, "https://www.nhs.uk/b")]
    result = validate_citations("First 【S2】 then [ s1 ]. Invalid 【S8】.", chunks)
    assert result.cited_indices == [2, 1]
    assert result.removed_markers == 1
    assert "First [S2] then [S1]" in result.text


@pytest.mark.parametrize(("generated", "mode"), [
    ("A supported sentence 【S1】.", "llm"),
    ("An uncited sentence.", "retrieval_only"),
    ("A sentence [S1] and an invalid reference 【S9】.", "retrieval_only"),
])
def test_pipeline_uses_source_excerpts_when_references_fail(monkeypatch, generated, mode):
    from app.rag import pipeline
    from app.rag.retriever import RetrievalResult

    chunk = _chunk(1, "https://www.nhs.uk/a", "A source excerpt.")
    monkeypatch.setattr(pipeline, "get_pipeline_status", lambda: {"index_ready": True})
    monkeypatch.setattr(pipeline, "retrieve", lambda *args, **kwargs: RetrievalResult([chunk], [], 0.9, 0.83))
    provider = SimpleNamespace(generate=lambda *args: SimpleNamespace(text=generated, model="test-provider"))
    monkeypatch.setattr(pipeline, "get_llm", lambda: provider)
    result = pipeline.answer_question("What is a normal menstrual cycle length?")
    assert result.mode == mode and result.sources[0].cited
    if mode == "retrieval_only":
        assert "A source excerpt." in result.answer and generated not in result.answer
    else:
        assert "[S1]" in result.answer and "【S1】" not in result.answer


def test_iron_question_uses_prepared_nhs_guidance(client):
    response = client.post("/api/chat", json={"question": "shall I take iron tablets"}).json()
    assert response["mode"] == "curated_guidance"
    assert response["answer"].startswith("Ask a clinician")
    assert response["sources"][0]["url"] == "https://www.nhs.uk/conditions/iron-deficiency-anaemia/"
    assert response["sources"][0]["cited"]


# ---- safety ------------------------------------------------------------------


def test_screen_question_is_advisory_only_now():
    # Urgency moved to app/triage (see tests/test_triage.py); this layer only adds advisory notices.
    assert screen_question("I am soaking a pad every hour and feel faint").level == "none"
    assert screen_question("I am pregnant and have shoulder pain with spotting").level == "none"


def test_advisory_patterns():
    diag = screen_question("Do I have PCOS? My periods are irregular.")
    assert diag.level == "advisory" and "diagnosis_request" in diag.flags
    med = screen_question("Which tablet should I take for period pain?")
    assert "medication_request" in med.flags
    hinglish = screen_question("Period dard ke liye konsi dawai lu?")
    assert "medication_request" in hinglish.flags


def test_ordinary_questions_are_not_flagged():
    assert screen_question("What is a normal menstrual cycle length?").level == "none"
    assert screen_question("What is endometriosis?").level == "none"


# ---- language ----------------------------------------------------------------


def test_language_detection():
    assert detect_language("What causes period pain?") == "en"
    assert detect_language("माहवारी में दर्द क्यों होता है?") == "hi"
    assert detect_language("Periods mein itna dard kyun hota hai?") == "hinglish"
    assert detect_language("PCOS kya hai aur iske symptoms kya hain") == "hinglish"
    assert resolve_language("What is PMS?", "hi") == ("en", "hi")
    assert resolve_language("Periods me dard kyu hota hai", "auto") == ("hinglish", "hinglish")


# ---- chunking ----------------------------------------------------------------


def test_chunking_tracks_sections_and_respects_size():
    text = "## Key facts\n\n" + ("Sentence one about periods. " * 30) + "\n\n## Causes\n\n" + ("Another fact here. " * 40)
    chunks = chunk_text(text, max_chars=500, min_chars=100)
    assert chunks, "expected chunks"
    assert all(c.char_count <= 560 for c in chunks)  # small slack for the overlap paragraph
    assert {c.section for c in chunks} == {"Key facts", "Causes"}
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_short_document_becomes_single_chunk():
    chunks = chunk_text("## Only\n\nShort paragraph.")
    assert len(chunks) == 1 and chunks[0].section == "Only"


# ---- prompt ------------------------------------------------------------------


def test_prompt_contains_numbered_evidence_and_language_rule():
    chunks = [_chunk(1, "https://www.who.int/a", "Alpha text"), _chunk(2, "https://www.nhs.uk/b", "Beta text")]
    prompt = build_prompt("What is PMS?", chunks, "hi", "Hindi", tracker_context="- Logged periods: 3")
    assert "[S1] WHO - Title 1 > Key facts\nAlpha text" in prompt.user
    assert "[S2]" in prompt.user and prompt.evidence_ids == [1, 2]
    assert "Devanagari" in prompt.system
    assert "explicit consent" in prompt.user
    assert "never diagnose" in prompt.system


@pytest.mark.parametrize("live", [True, False])
def test_india_contacts_in_answers_and_expanded_sources(monkeypatch, live):
    from app.rag import pipeline
    from app.rag.retriever import RetrievalResult

    chunk = _chunk(1, "https://www.nhs.uk/a", "Contact NHS 111 for urgent advice.")
    chunk.payload.section = "Immediate action: call 999"
    monkeypatch.setattr(pipeline, "get_pipeline_status", lambda: {"index_ready": True})
    monkeypatch.setattr(pipeline, "retrieve", lambda *args, **kwargs: RetrievalResult([chunk], [], 0.95, 0.83))
    provider = SimpleNamespace(generate=lambda *args: SimpleNamespace(text="Turant ९९९ call karein [S1].", model="test"))
    monkeypatch.setattr(pipeline, "get_llm", lambda: provider)
    r = pipeline.answer_question("What is a typical menstrual cycle?", allow_live_model=live)
    assert r.mode == "retrieval_only" and "112" in r.answer
    assert all(n not in r.model_dump_json() for n in ("111", "999", "९९९"))
    assert r.sources[0].url == chunk.payload.url


# ---- external audit (December): iron paraphrases reach the prepared, cited answer -------------------------
@pytest.mark.parametrize("q", [
    "Would starting iron pills help me?", "Should I start taking iron tablets?", "Is it ok for me to take iron supplements?",
    "kya mujhe iron ki goli leni chahiye", "iron tablet se fayda hoga kya", "क्या मुझे आयरन की गोली लेनी चाहिए?",
    "Do I need iron tablets?",
])
def test_personal_iron_questions_get_the_prepared_answer(q):
    from app.rag.iron_guidance import iron_start_guidance

    assert iron_start_guidance(q, "en") is not None


@pytest.mark.parametrize("q", ["What does iron do in the body?", "Which foods have iron?", "How long do iron tablets take to work?"])
def test_general_iron_questions_go_to_retrieval(q):
    from app.rag.iron_guidance import iron_start_guidance

    assert iron_start_guidance(q, "en") is None
