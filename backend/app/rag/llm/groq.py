"""Groq (OpenAI-compatible chat completions) with a fallback model.

The main model (default openai/gpt-oss-120b) answers; if it is rate-limited, overloaded, times out
or is not available to this key, the same request goes to the fallback model (default
openai/gpt-oss-20b). A rejected key is not retried: the fallback would fail the same way.
"""
from __future__ import annotations

import logging
from math import isfinite

import httpx

from app.rag.llm.base import LLMRateLimited, LLMResult, LLMUnavailable

log = logging.getLogger("sakhisahay.llm.groq")


class GroqProvider:
    name = "groq"

    def __init__(
        self,
        api_key: str,
        model: str,
        fallback_model: str | None,
        timeout_seconds: float,
        base_url: str = "https://api.groq.com/openai/v1",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model = model
        self.fallback_model = fallback_model if fallback_model and fallback_model != model else None
        self._client = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout_seconds,
            transport=transport,
        )

    def generate(self, system: str, user: str) -> LLMResult:
        models = [self.model] + ([self.fallback_model] if self.fallback_model else [])
        last: LLMUnavailable | None = None
        retry_window: float | None = None
        for i, model in enumerate(models):
            try:
                return self._call(model, system, user)
            except LLMUnavailable as exc:
                last = exc
                if isinstance(exc, LLMRateLimited) and exc.retry_after_seconds is not None:
                    retry_window = max(retry_window or 0, exc.retry_after_seconds)
                if not exc.retryable or i == len(models) - 1:
                    if isinstance(exc, LLMRateLimited) and retry_window != exc.retry_after_seconds:
                        raise LLMRateLimited(retry_window) from exc
                    raise
                log.warning("groq model %s failed (%s); trying fallback %s", model, exc.reason, models[i + 1])
        raise last or LLMUnavailable("The language model could not be reached.")

    def _call(self, model: str, system: str, user: str) -> LLMResult:
        body = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2,
            "max_completion_tokens": 2048,
            # gpt-oss models reason before answering; keep it short and out of the answer text.
            "reasoning_effort": "low",
            "include_reasoning": False,
        }
        try:
            response = self._client.post("/chat/completions", json=body)
        except httpx.HTTPError as exc:
            log.warning("groq call failed: %s", type(exc).__name__)
            raise LLMUnavailable("Could not reach the language model (timeout or network error).", retryable=True) from exc

        code = response.status_code
        if code in (401, 403):
            raise LLMUnavailable("The language-model API key was rejected. Check GROQ_API_KEY.")
        if code == 429:
            try:
                retry_after = float(response.headers.get("retry-after", ""))
            except ValueError:
                retry_after = None
            if retry_after is not None and (not isfinite(retry_after) or retry_after < 0):
                retry_after = None
            raise LLMRateLimited(retry_after)
        if code == 404:
            raise LLMUnavailable(f"The model {model} is not available to this key.", retryable=True)
        if code >= 500:
            raise LLMUnavailable("The language-model service is temporarily unavailable.", retryable=True)
        if code >= 400:
            log.warning("groq api error code=%s", code)
            raise LLMUnavailable("The language model could not process this request.")

        try:
            data = response.json()
            choice = data["choices"][0]
            text = (choice["message"].get("content") or "").strip()
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMUnavailable("The language model returned an unreadable response.", retryable=True) from exc
        if not text:
            raise LLMUnavailable(f"The language model returned no answer (finish_reason={choice.get('finish_reason')}).", retryable=True)
        usage = data.get("usage") or {}
        return LLMResult(
            text=text,
            model=data.get("model") or model,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )
