"""Groq provider: main model, fallback on transient failures, no fallback on a bad key. No network."""
import json

import httpx
import pytest

from app.rag.llm.base import LLMRateLimited, LLMUnavailable
from app.rag.llm.groq import GroqProvider

MAIN, FALLBACK = "openai/gpt-oss-120b", "openai/gpt-oss-20b"


def ok(model, text="Cycles of 21 to 35 days are usually normal [1]."):
    return httpx.Response(200, json={"model": model, "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
                                     "usage": {"prompt_tokens": 120, "completion_tokens": 30}})


def provider(handler):
    calls = []

    def record(request: httpx.Request):
        body = json.loads(request.content)
        calls.append(body)
        return handler(body["model"])

    return GroqProvider("test-key", MAIN, FALLBACK, 5, transport=httpx.MockTransport(record)), calls


def test_main_model_answers():
    p, calls = provider(lambda m: ok(m))
    r = p.generate("system", "question")
    assert r.model == MAIN and r.text.startswith("Cycles") and r.input_tokens == 120
    assert [c["model"] for c in calls] == [MAIN]
    assert calls[0]["messages"][0] == {"role": "system", "content": "system"}
    assert calls[0]["include_reasoning"] is False


@pytest.mark.parametrize("status", [429, 500, 503, 404])
def test_falls_back_on_transient_errors(status):
    p, calls = provider(lambda m: httpx.Response(status) if m == MAIN else ok(m))
    r = p.generate("s", "q")
    assert r.model == FALLBACK
    assert [c["model"] for c in calls] == [MAIN, FALLBACK]


def test_falls_back_on_timeout():
    def handler(m):
        if m == MAIN:
            raise httpx.ReadTimeout("slow")
        return ok(m)

    p, calls = provider(handler)
    assert p.generate("s", "q").model == FALLBACK


def test_bad_key_is_not_retried():
    p, calls = provider(lambda m: httpx.Response(401))
    with pytest.raises(LLMUnavailable, match="GROQ_API_KEY"):
        p.generate("s", "q")
    assert len(calls) == 1


def test_both_fail_raises_retryable():
    p, calls = provider(lambda m: httpx.Response(503))
    with pytest.raises(LLMUnavailable) as e:
        p.generate("s", "q")
    assert e.value.retryable and len(calls) == 2


def test_rate_limit_exposes_provider_retry_window():
    p, calls = provider(lambda m: httpx.Response(429, headers={"Retry-After": "20" if m == MAIN else "3"}))
    with pytest.raises(LLMRateLimited) as e:
        p.generate("s", "q")
    assert e.value.retry_after_seconds == 20
    assert len(calls) == 2


def test_empty_answer_falls_back():
    p, calls = provider(lambda m: ok(m, text="") if m == MAIN else ok(m))
    assert p.generate("s", "q").model == FALLBACK
