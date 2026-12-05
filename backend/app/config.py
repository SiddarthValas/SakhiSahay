from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime configuration. Values come from environment variables or backend/.env."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    auth_mode: Literal["local", "session"] = "local"
    auth_origin: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./data/runtime/sakhisahay.db"

    llm_provider: Literal["gemini", "groq", "none"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    # Tried when the main model is rate-limited, overloaded, times out or is unavailable.
    groq_fallback_model: str = "openai/gpt-oss-20b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    llm_timeout_seconds: float = 40.0

    embedding_model: str = "intfloat/multilingual-e5-small"
    qdrant_path: str = "./data/runtime/qdrant"
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "sakhisahay_knowledge"

    retrieval_top_k: int = Field(default=6, ge=1, le=20)
    # Cosine-similarity gates below which evidence is treated as insufficient.
    # multilingual-e5 compresses scores into ~0.75-0.93 and cross-lingual queries
    # score ~0.05 lower than English ones, hence per-language gates. Calibrated on
    # evaluation/eval_questions.yaml (see docs/evaluation) - not a universal constant.
    retrieval_min_score: float = Field(default=0.83, ge=0.0, le=1.0)
    retrieval_min_score_hi: float = Field(default=0.78, ge=0.0, le=1.0)
    retrieval_min_score_hinglish: float = Field(default=0.80, ge=0.0, le=1.0)

    # Hybrid retrieval (Jha et al., CMU 2026): dense E5 + BM25 fused with Reciprocal Rank Fusion,
    # optionally reranked by a cross-encoder. "dense" reproduces the mid-semester behaviour.
    retrieval_mode: Literal["dense", "hybrid"] = "hybrid"
    # Hindi / Hinglish questions: add English equivalents to the keyword half only (app/rag/glossary.py).
    retrieval_glossary_enabled: bool = True
    rrf_k: int = Field(default=60, ge=1)
    # Empty = no reranker. Examples: "ncbi/MedCPT-Cross-Encoder" (English, as in the CMU paper),
    # "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1" (multilingual).
    reranker_model: str = ""
    rerank_candidates: int = Field(default=20, ge=1, le=100)

    # Safety triage (app/triage). The semantic matcher adds paraphrase recall on top of the rules;
    # its threshold is calibrated on the dev split of evaluation/triage_cases.yaml.
    triage_semantic_enabled: bool = True
    # Second-opinion classifiers; the final level is the most urgent of rules, semantic and these.
    triage_learned_enabled: bool = True    # embedding + logistic regression (app/triage/level_model.json), offline
    # Language-model classifier (Groq gpt-oss-120b in the comparison). Chosen by the pre-registered rule in
    # docs/evaluation/triage-comparison.md; without a provider it is skipped and the rules decide.
    triage_llm_enabled: bool = True
    triage_llm_timeout_seconds: float = Field(default=8.0, ge=1.0, le=60.0)
    triage_semantic_threshold: float = Field(default=0.89, ge=0.0, le=1.0)  # calibrated on dev (v2)
    # A semantic match must beat the closest everyday phrase (semantic.NEUTRAL_ANCHORS) by this much.
    triage_semantic_margin: float = Field(default=0.03, ge=0.0, le=0.5)  # calibrated on dev (v2)

    def gate_for_language(self, language: str) -> float:
        if language == "hi":
            return self.retrieval_min_score_hi
        if language == "hinglish":
            return self.retrieval_min_score_hinglish
        return self.retrieval_min_score

    knowledge_dir: Path = BACKEND_DIR / "data" / "knowledge"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def resolve_path(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else (BACKEND_DIR / path).resolve()

    @property
    def resolved_database_url(self) -> str:
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix) and not self.database_url.startswith(prefix + "/"):
            relative = self.database_url[len(prefix) :]
            if relative.startswith("./"):
                relative = relative[2:]
            return prefix + str((BACKEND_DIR / relative).resolve())
        return self.database_url

    @property
    def llm_enabled(self) -> bool:
        if self.llm_provider == "gemini":
            return bool(self.gemini_api_key)
        if self.llm_provider == "groq":
            return bool(self.groq_api_key)
        return False

    @property
    def llm_model(self) -> str | None:
        if not self.llm_enabled:
            return None
        if self.llm_provider == "groq":
            return f"{self.groq_model} (fallback {self.groq_fallback_model})" if self.groq_fallback_model else self.groq_model
        return self.gemini_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
