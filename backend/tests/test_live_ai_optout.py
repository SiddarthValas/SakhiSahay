"""Live AI off means no message text reaches any language model: not the answer, not the triage check."""
from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.rag.retriever import RetrievalResult


@pytest.fixture
def spy_provider(monkeypatch):
    from app.rag import pipeline
    from app.rag.llm import factory
    from app.triage import llm_classifier

    calls = []

    def generate(system, user):
        calls.append(user)
        return SimpleNamespace(text='{"level": "ROUTINE", "category": "", "reason": "x"}', model="spy")

    provider = SimpleNamespace(generate=generate, model="spy")
    monkeypatch.setattr(pipeline, "get_llm", lambda: provider)
    monkeypatch.setattr(factory, "get_llm", lambda: provider)
    llm_classifier.classify.cache_clear()
    monkeypatch.setattr(get_settings(), "triage_llm_enabled", True)
    monkeypatch.setattr(pipeline, "get_pipeline_status", lambda: {"index_ready": True})
    monkeypatch.setattr(pipeline, "retrieve", lambda *a, **k: RetrievalResult([], [], None, 0.83))
    return calls


BODY = {
    "question": "Is this spotting normal at 8 weeks?",
    "history": ["I am pregnant", "I had some cramps yesterday"],
    "life_stage": "pregnant",
}


@pytest.mark.parametrize("anonymous", [False, True])
def test_live_ai_off_sends_nothing_to_any_model(client, spy_provider, anonymous):
    r = client.post("/api/chat", json={**BODY, "allow_live_model": False, "anonymous": anonymous})
    assert r.status_code == 200, r.text
    assert spy_provider == []


def test_live_ai_on_does_use_the_triage_check(client, spy_provider):
    client.post("/api/chat", json={**BODY, "allow_live_model": True})
    assert any("spotting" in u for u in spy_provider)


@pytest.mark.parametrize("question, category", [
    ("I gave birth 2 weeks ago and now I have chest pain and trouble breathing", "chest_breathing_emergency"),
    ("I'm 32 weeks and there's a continuous watery leak", "waters_breaking"),
])
@pytest.mark.parametrize("live", [False, True])
def test_audit_scenarios_reply_with_the_prepared_urgent_advice(client, spy_provider, question, category, live):
    from app.triage.templates import get_template

    body = client.post("/api/chat", json={"question": question, "allow_live_model": live}).json()
    assert body["triage"]["level"] == "EMERGENCY_NOW" and body["triage"]["category"] == category
    assert get_template(category).body["en"] in body["answer"]
    assert "menopause" not in body["answer"].lower()


@pytest.mark.parametrize("failure", ["rate_limited", "unavailable"])
def test_audit_scenarios_survive_a_failing_provider(client, monkeypatch, failure):
    from app.rag import pipeline
    from app.rag.llm import factory
    from app.rag.llm.base import LLMRateLimited, LLMUnavailable
    from app.triage import llm_classifier
    from app.triage.templates import get_template

    def generate(system, user):
        raise LLMRateLimited(30) if failure == "rate_limited" else LLMUnavailable("down", retryable=True)

    provider = SimpleNamespace(generate=generate, model="broken")
    monkeypatch.setattr(pipeline, "get_llm", lambda: provider)
    monkeypatch.setattr(factory, "get_llm", lambda: provider)
    llm_classifier.classify.cache_clear()
    monkeypatch.setattr(get_settings(), "triage_llm_enabled", True)
    for q, cat in [("I gave birth 2 weeks ago and now I have chest pain and trouble breathing", "chest_breathing_emergency"),
                   ("I'm 32 weeks and there's a continuous watery leak", "waters_breaking")]:
        body = client.post("/api/chat", json={"question": q}).json()
        assert body["triage"]["category"] == cat and get_template(cat).body["en"] in body["answer"]
