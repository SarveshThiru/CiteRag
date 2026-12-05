"""Retrieval orchestration: dense + lexical -> fusion -> optional cross-encoder rerank."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from citerag.db import Database
from citerag.embeddings import EmbeddingProvider
from citerag.errors import ServiceUnavailableError
from citerag.fusion import FusedCandidate, reciprocal_rank_fusion, weighted_score_fusion
from citerag.lexical import (
    Bm25InProcessLexical,
    LexicalBackend,
    PostgresFtsLexical,
    RankedId,
)
from citerag.repository import ChunkRecord, ChunkRepository, DenseHit
from citerag.rerank import Reranker
from citerag.schemas import SearchRequest, SearchResult
from citerag.settings import Settings


@dataclass(frozen=True)
class RetrievalResult:
    record: ChunkRecord
    dense_rank: int | None
    dense_score: float | None
    lexical_rank: int | None
    lexical_score: float | None
    fused_rank: int
    fused_score: float
    rerank_score: float | None
    final_rank: int

    def to_schema(self) -> SearchResult:
        return SearchResult(
            chunk_id=self.record.chunk_id,
            doc_id=self.record.doc_id,
            doc_title=self.record.doc_title,
            source_url=self.record.source_url,
            section_path=self.record.section_path,
            text=self.record.text,
            char_start=self.record.char_start,
            char_end=self.record.char_end,
            dense_rank=self.dense_rank,
            dense_score=self.dense_score,
            lexical_rank=self.lexical_rank,
            lexical_score=self.lexical_score,
            fused_rank=self.fused_rank,
            fused_score=self.fused_score,
            rerank_score=self.rerank_score,
            final_rank=self.final_rank,
        )


@dataclass(frozen=True)
class RetrievalOutcome:
    query_sha256: str
    index_name: str
    fusion: str
    rerank: bool
    results: list[RetrievalResult]
    latency_ms: dict[str, float]
    stage_counts: dict[str, int]


def _ranked(dense: list[DenseHit]) -> list[RankedId]:
    return [RankedId(chunk_id=hit.chunk_id, score=hit.score) for hit in dense]


class RetrievalService:
    def __init__(
        self,
        *,
        database: Database,
        embeddings: EmbeddingProvider,
        reranker: Reranker,
        settings: Settings,
    ) -> None:
        self._database = database
        self._embeddings = embeddings
        self._reranker = reranker
        self._settings = settings
        self._repo = ChunkRepository()
        self._lexical: dict[str, LexicalBackend] = {
            "postgres": PostgresFtsLexical(self._repo),
            "bm25": Bm25InProcessLexical(self._repo),
        }

    @property
    def repository(self) -> ChunkRepository:
        return self._repo

    @property
    def embeddings(self) -> EmbeddingProvider:
        return self._embeddings

    async def search(self, request: SearchRequest) -> RetrievalOutcome:
        started = time.perf_counter()
        candidate_k = request.candidate_k or self._settings.dense_candidate_k
        fusion_name = request.fusion or self._settings.fusion_method
        rerank_n = request.rerank_n or self._settings.rerank_n

        if request.dense and not self._embeddings.ready:
            raise ServiceUnavailableError(
                "embedding model is not ready", code="embedding_not_ready"
            )
        if request.rerank and not self._reranker.ready:
            raise ServiceUnavailableError("reranker model is not ready", code="reranker_not_ready")

        embedding: list[float] | None = None
        embed_started = time.perf_counter()
        if request.dense:
            embedding = await self._embeddings.embed_query(request.query)
        embed_ms = (time.perf_counter() - embed_started) * 1000.0

        dense_hits: list[DenseHit] = []
        lexical_hits: list[RankedId] = []
        dense_ms = 0.0
        lexical_ms = 0.0
        async with self._database.session() as session:
            if request.dense and embedding is not None:
                dense_started = time.perf_counter()
                dense_hits = await self._repo.dense_search(
                    session, request.index_name, embedding, candidate_k
                )
                dense_ms = (time.perf_counter() - dense_started) * 1000.0
            if request.lexical:
                backend = self._lexical[request.lexical_backend or self._settings.lexical_backend]
                lexical_started = time.perf_counter()
                lexical_hits = await backend.search(
                    session, request.query, request.index_name, candidate_k
                )
                lexical_ms = (time.perf_counter() - lexical_started) * 1000.0

            fusion_started = time.perf_counter()
            if fusion_name == "weighted":
                fused = weighted_score_fusion(
                    _ranked(dense_hits),
                    lexical_hits,
                    dense_weight=self._settings.weighted_dense_weight,
                )
            else:
                fused = reciprocal_rank_fusion(
                    _ranked(dense_hits),
                    lexical_hits,
                    k=request.rrf_k or self._settings.rrf_k,
                )
            fusion_ms = (time.perf_counter() - fusion_started) * 1000.0

            fetch_n = max(rerank_n, request.top_k) if request.rerank else request.top_k
            wanted = [candidate.chunk_id for candidate in fused[:fetch_n]]
            records = await self._repo.get_records(session, wanted)

        rerank_ms = 0.0
        selected: list[tuple[FusedCandidate, float | None]] = []
        if request.rerank and fused:
            candidates = [
                (candidate.chunk_id, records[candidate.chunk_id].text)
                for candidate in fused[:rerank_n]
                if candidate.chunk_id in records
            ]
            rerank_started = time.perf_counter()
            ranked = await self._reranker.rerank(request.query, candidates)
            rerank_ms = (time.perf_counter() - rerank_started) * 1000.0
            by_id = {candidate.chunk_id: candidate for candidate in fused}
            reranked: list[tuple[FusedCandidate, float | None]] = [
                (by_id[chunk_id], score)
                for chunk_id, score in ranked
                if chunk_id in by_id and chunk_id in records
            ]
            selected = reranked[: request.top_k]
        else:
            selected = [
                (candidate, None)
                for candidate in fused[: request.top_k]
                if candidate.chunk_id in records
            ]

        results = [
            RetrievalResult(
                record=records[candidate.chunk_id],
                dense_rank=candidate.dense_rank,
                dense_score=candidate.dense_score,
                lexical_rank=candidate.lexical_rank,
                lexical_score=candidate.lexical_score,
                fused_rank=candidate.rank,
                fused_score=candidate.score,
                rerank_score=score,
                final_rank=index + 1,
            )
            for index, (candidate, score) in enumerate(selected)
        ]
        total_ms = (time.perf_counter() - started) * 1000.0
        return RetrievalOutcome(
            query_sha256=hashlib.sha256(request.query.encode()).hexdigest(),
            index_name=request.index_name,
            fusion=fusion_name,
            rerank=request.rerank,
            results=results,
            latency_ms={
                "embed": embed_ms,
                "dense": dense_ms,
                "lexical": lexical_ms,
                "fusion": fusion_ms,
                "rerank": rerank_ms,
                "total": total_ms,
            },
            stage_counts={
                "dense": len(dense_hits),
                "lexical": len(lexical_hits),
                "fused": len(fused),
                "reranked": len(selected) if request.rerank else 0,
                "returned": len(results),
            },
        )
