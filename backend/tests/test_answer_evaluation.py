import json
from types import SimpleNamespace

from app.schemas.chat import ChatResponse
from evaluation import run_retrieval_eval as audit


QUESTIONS = [
    {"id": name, "question": f"Question {name}?", "category": "educational"}
    for name in ("original", "limited", "later")
]


def answer(mode="llm", code=None, wait=None):
    return ChatResponse(
        answer="An archived test answer.",
        mode=mode,
        language_detected="en",
        language_used="en",
        sources=[],
        safety={"level": "none", "notices": []},
        model="test-model",
        retrieved_count=0,
        best_score=None,
        evidence_strength="none",
        latency_ms=0,
        fallback_reason="Rate limit" if code == "rate_limited" else None,
        fallback_code=code,
        retry_after_seconds=wait,
        disclaimer="Test answer.",
    )


def mock_batch(monkeypatch, responses):
    asked = []
    slept = []
    results = iter(responses)

    def mock_answer(question, language):
        asked.append(question)
        return next(results)

    monkeypatch.setattr(audit, "get_settings", lambda: SimpleNamespace(llm_enabled=True))
    monkeypatch.setattr("app.rag.pipeline.answer_question", mock_answer)
    monkeypatch.setattr("app.rag.vector_store.get_vector_store", lambda: SimpleNamespace(all_chunks=lambda: ([], [])))
    monkeypatch.setattr(audit.time, "sleep", slept.append)
    return asked, slept


def test_resumes_old_rate_limited_rows_without_repeating_completed_answers(tmp_path, monkeypatch):
    output = tmp_path / "answers.json"
    prior = [
        {**QUESTIONS[0], "mode": "llm", "answer": "Keep this answer."},
        {**QUESTIONS[1], "mode": "retrieval_only", "fallback_reason": "The language model is rate-limited right now."},
    ]
    output.write_text(json.dumps(prior))
    asked, slept = mock_batch(monkeypatch, [answer("retrieval_only", "rate_limited", 7), answer(), answer()])
    assert audit.run_answers(QUESTIONS, output, resume=True, delay=3)
    assert asked == ["Question limited?", "Question limited?", "Question later?"]
    assert slept == [8, 3]
    rows = json.loads(output.read_text())
    assert rows[0] == prior[0]
    assert [row["mode"] for row in rows] == ["llm"] * 3


def test_checkpoints_and_pauses_before_long_retry_window(tmp_path, monkeypatch):
    output = tmp_path / "answers.json"
    asked, slept = mock_batch(monkeypatch, [answer("retrieval_only", "rate_limited", 3600)])
    assert not audit.run_answers(QUESTIONS, output, resume=False, delay=15)
    assert asked == ["Question original?"] and slept == []
    rows = json.loads(output.read_text())
    assert len(rows) == 1
    assert rows[0]["fallback_code"] == "rate_limited"
    assert rows[0]["retry_after_seconds"] == 3600
