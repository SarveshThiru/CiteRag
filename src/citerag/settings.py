"""Typed application settings. Every tunable lives here (ADR-010)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CITERAG_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_name: str = "citerag"
    version: str = "0.1.0"
    environment: Literal["dev", "test", "prod"] = "dev"
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://citerag:citerag@localhost:5433/citerag"
    db_pool_size: int = 10
    db_max_overflow: int = 5
    db_echo: bool = False
    db_command_timeout_s: float = 10.0

    # HTTP / auth / abuse limits
    api_key_hashes: str = ""
    auth_required: bool = True
    rate_limit_per_minute: int = 60
    rate_limit_burst: int = 20
    max_request_bytes: int = 1_048_576
    max_upload_bytes: int = 10_485_760
    max_pdf_pages: int = 200
    request_timeout_s: float = 30.0

    # Chunking
    chunk_size_tokens: int = 400
    chunk_overlap_pct: float = 0.15
    semantic_min_tokens: int = 100
    semantic_max_tokens: int = 400

    # Embeddings
    embedding_provider: Literal["local", "hosted", "fake"] = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    embedding_batch_size: int = 32
    embedding_query_prefix: str = "Represent this sentence for searching relevant passages: "
    embedding_cache_dir: Path | None = Path(".cache/embeddings")
    hosted_embedding_url: str = "https://api.openai.com/v1/embeddings"
    hosted_embedding_model: str = "text-embedding-3-small"
    hosted_embedding_api_key: SecretStr | None = None
    hosted_embedding_timeout_s: float = 15.0

    # Retrieval / fusion / rerank
    lexical_backend: Literal["postgres", "bm25"] = "postgres"
    dense_candidate_k: int = 50
    lexical_candidate_k: int = 50
    default_top_k: int = 5
    fusion_method: Literal["rrf", "weighted"] = "rrf"
    rrf_k: int = 60
    weighted_dense_weight: float = 0.5
    reranker_provider: Literal["cross_encoder", "identity"] = "cross_encoder"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_max_length: int = 512
    rerank_n: int = 30
    rerank_batch_size: int = 32

    # Generation
    generator_provider: Literal["anthropic", "nvidia", "fake"] = "fake"
    anthropic_api_key: SecretStr | None = None
    nvidia_api_key: SecretStr | None = None
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    gen_model: str = "claude-haiku-4-5"
    generation_max_tokens: int = 512
    generation_timeout_s: float = 30.0
    generation_retries: int = 2
    generation_temperature: float = 0.0
    max_context_tokens: int = 6000
    max_retrieved_for_answer: int = 10
    max_usd_per_day: float = 5.0
    judge_model: str = "claude-sonnet-4-5"
    pricing_path: Path = Path("eval/pricing.yaml")

    # Eval
    baseline_path: Path = Path("eval/baseline.json")
    eval_results_dir: Path = Path("eval/results")
    recall5_max_drop: float = 0.02
    mrr_max_drop: float = 0.02
    search_p95_max_ms: float = 300.0

    @field_validator("log_level")
    @classmethod
    def _valid_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {sorted(allowed)}")
        return upper

    @field_validator("api_key_hashes")
    @classmethod
    def _valid_hashes(cls, value: str) -> str:
        for item in (part.strip() for part in value.split(",")):
            if item and (len(item) != 64 or any(c not in "0123456789abcdef" for c in item.lower())):
                raise ValueError("api_key_hashes must be comma-separated sha256 hex digests")
        return value

    @model_validator(mode="after")
    def _validate(self) -> Settings:
        if not 0.0 <= self.chunk_overlap_pct < 1.0:
            raise ValueError("chunk_overlap_pct must be in [0, 1)")
        if self.chunk_size_tokens < 50:
            raise ValueError("chunk_size_tokens must be >= 50")
        if self.semantic_min_tokens >= self.semantic_max_tokens:
            raise ValueError("semantic_min_tokens must be < semantic_max_tokens")
        if self.embedding_dim <= 0:
            raise ValueError("embedding_dim must be positive")
        if not 1 <= self.default_top_k <= 50:
            raise ValueError("default_top_k must be in [1, 50]")
        if not 1 <= self.rerank_n <= 200:
            raise ValueError("rerank_n must be in [1, 200]")
        if not 1 <= self.dense_candidate_k <= 200:
            raise ValueError("dense_candidate_k must be in [1, 200]")
        if not 1 <= self.lexical_candidate_k <= 200:
            raise ValueError("lexical_candidate_k must be in [1, 200]")
        if not 0.0 <= self.weighted_dense_weight <= 1.0:
            raise ValueError("weighted_dense_weight must be in [0, 1]")
        if self.max_usd_per_day < 0:
            raise ValueError("max_usd_per_day must be >= 0")
        if self.auth_required and not self.api_key_hash_set:
            raise ValueError("auth_required=true needs at least one CITERAG_API_KEY_HASHES entry")
        if self.embedding_provider == "hosted" and not self.hosted_embedding_api_key:
            raise ValueError("hosted embeddings need CITERAG_HOSTED_EMBEDDING_API_KEY")
        if self.generator_provider == "anthropic" and not self.anthropic_api_key:
            raise ValueError("anthropic generator needs CITERAG_ANTHROPIC_API_KEY")
        if self.generator_provider == "nvidia" and not self.nvidia_api_key:
            raise ValueError("nvidia generator needs CITERAG_NVIDIA_API_KEY")
        return self

    @property
    def api_key_hash_set(self) -> frozenset[str]:
        return frozenset(
            part.strip().lower() for part in self.api_key_hashes.split(",") if part.strip()
        )

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+asyncpg", "").replace(
            "postgresql://", "postgresql+psycopg://"
        )

    @staticmethod
    def hash_api_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    @property
    def secret_values(self) -> tuple[str, ...]:
        values = [
            self.anthropic_api_key.get_secret_value() if self.anthropic_api_key else "",
            self.hosted_embedding_api_key.get_secret_value()
            if self.hosted_embedding_api_key
            else "",
            self.nvidia_api_key.get_secret_value() if self.nvidia_api_key else "",
        ]
        return tuple(value for value in values if value)
