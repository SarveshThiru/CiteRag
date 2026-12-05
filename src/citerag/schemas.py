"""Pydantic v2 API contracts. These models generate the OpenAPI schema."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

IndexName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
ChunkStrategy = Literal["fixed", "semantic"]
QueryText = Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HealthResponse(BaseModel):
    status: str
    version: str


class ReadinessChecks(BaseModel):
    database: bool
    embedding_model: bool
    reranker: bool


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks


class IngestResponse(BaseModel):
    doc_id: str
    status: Literal["created", "updated", "unchanged"]
    chunks_created: int
    index_name: str
    strategy: ChunkStrategy


class SearchRequest(StrictModel):
    query: QueryText
    index_name: IndexName = "fixed"
    top_k: int = Field(default=5, ge=1, le=20)
    candidate_k: int | None = Field(default=None, ge=1, le=200)
    dense: bool = True
    lexical: bool = True
    fusion: Literal["rrf", "weighted"] | None = None
    rerank: bool = True
    rerank_n: int | None = Field(default=None, ge=1, le=200)
    rrf_k: int | None = Field(default=None, ge=1, le=1000)
    lexical_backend: Literal["postgres", "bm25"] | None = None

    @field_validator("query")
    @classmethod
    def _no_control_bytes(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("query must not contain NUL bytes")
        if not value.strip():
            raise ValueError("query must not be blank")
        return value.strip()

    @model_validator(mode="after")
    def _at_least_one_retriever(self) -> SearchRequest:
        if not self.dense and not self.lexical:
            raise ValueError("at least one of dense/lexical must be enabled")
        if self.rerank_n is not None and self.rerank and self.rerank_n < self.top_k:
            raise ValueError("rerank_n must be >= top_k")
        return self


class SearchResult(BaseModel):
    chunk_id: str
    doc_id: str
    doc_title: str
    source_url: str | None
    section_path: str
    text: str
    char_start: int
    char_end: int
    dense_rank: int | None
    dense_score: float | None
    lexical_rank: int | None
    lexical_score: float | None
    fused_rank: int | None
    fused_score: float | None
    rerank_score: float | None
    final_rank: int


class SearchLatency(BaseModel):
    embed_ms: float
    dense_ms: float
    lexical_ms: float
    fusion_ms: float
    rerank_ms: float
    total_ms: float


class SearchResponse(BaseModel):
    query_sha256: str
    index_name: str
    fusion: str
    rerank: bool
    results: list[SearchResult]
    latency_ms: SearchLatency
    stage_counts: dict[str, int]


class AnswerRequest(SearchRequest):
    top_k: int = Field(default=5, ge=1, le=10)
    retry_on_invalid_citation: bool = True


class Usage(BaseModel):
    input_tokens: int
    output_tokens: int
    generator_model: str


class AnswerLatency(SearchLatency):
    generate_ms: float


class QuoteSpan(BaseModel):
    char_start: int
    char_end: int
    quote: str


class Citation(BaseModel):
    chunk_id: str
    doc_id: str
    doc_title: str
    source_url: str | None
    section_path: str
    quote_span: QuoteSpan


class AnswerResponse(BaseModel):
    answer: str
    citations: list[Citation]
    abstained: bool
    invalid_citation: bool
    retried: bool
    uncited_sentence_count: int
    citation_validity_rate: float
    usage: Usage
    latency_ms: AnswerLatency
    cost_usd: float
    guard_triggered: bool = False
    prompt_version: str = "answer_v1"


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
