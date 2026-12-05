"""Lexical retrieval adapters: Postgres FTS (default) and in-process BM25 (comparison)."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class RankedId:
    chunk_id: str
    score: float


class LexicalSource(Protocol):
    async def lexical_fts(
        self, session: AsyncSession, query: str, index_name: str, limit: int
    ) -> list[RankedId]: ...

    async def all_chunk_texts(
        self, session: AsyncSession, index_name: str
    ) -> list[tuple[str, str]]: ...

    async def chunk_index_stats(
        self, session: AsyncSession, index_name: str
    ) -> tuple[int, str]: ...


class LexicalBackend(Protocol):
    name: str

    async def search(
        self, session: AsyncSession, query: str, index_name: str, limit: int
    ) -> list[RankedId]: ...


class PostgresFtsLexical:
    """Postgres websearch FTS with ts_rank_cd. This is NOT BM25 (see ADR-004)."""

    name = "postgres_fts"

    def __init__(self, source: LexicalSource) -> None:
        self._source = source

    async def search(
        self, session: AsyncSession, query: str, index_name: str, limit: int
    ) -> list[RankedId]:
        return await self._source.lexical_fts(session, query, index_name, limit)


def _tokenize(text: str) -> list[str]:
    # Keep SQL identifiers such as pg_stat_activity intact as one token.
    return re.findall(r"[A-Za-z0-9_]+", text.lower())


class Bm25InProcessLexical:
    """rank_bm25 over all chunks of an index. Comparison backend, not the production default."""

    name = "bm25"

    def __init__(self, source: LexicalSource) -> None:
        self._source = source
        self._lock = asyncio.Lock()
        self._cache_key: tuple[str, int, str] | None = None
        self._chunk_ids: list[str] = []
        self._bm25: Any = None

    async def _ensure_index(self, session: AsyncSession, index_name: str) -> None:
        count, newest = await self._source.chunk_index_stats(session, index_name)
        key = (index_name, count, newest)
        if key == self._cache_key:
            return
        async with self._lock:
            count, newest = await self._source.chunk_index_stats(session, index_name)
            key = (index_name, count, newest)
            if key == self._cache_key:
                return
            rows = await self._source.all_chunk_texts(session, index_name)
            corpus = [_tokenize(text) for _, text in rows]
            if corpus:
                from rank_bm25 import BM25Okapi  # noqa: PLC0415 - lazy optional import

                bm25 = await asyncio.to_thread(BM25Okapi, corpus)
            else:
                bm25 = None
            self._chunk_ids = [chunk_id for chunk_id, _ in rows]
            self._bm25 = bm25
            self._cache_key = key

    async def search(
        self, session: AsyncSession, query: str, index_name: str, limit: int
    ) -> list[RankedId]:
        await self._ensure_index(session, index_name)
        if self._bm25 is None:
            return []
        tokens = _tokenize(query)
        if not tokens:
            return []
        bm25 = self._bm25

        def score() -> list[float]:
            return [float(value) for value in bm25.get_scores(tokens).tolist()]

        scores = await asyncio.to_thread(score)
        ranked = sorted(
            ((chunk_id, value) for chunk_id, value in zip(self._chunk_ids, scores, strict=True)),
            key=lambda pair: (-pair[1], pair[0]),
        )
        return [
            RankedId(chunk_id=chunk_id, score=value)
            for chunk_id, value in ranked[:limit]
            if value > 0.0
        ]


def build_lexical_backend(settings_backend: str, source: LexicalSource) -> LexicalBackend:
    if settings_backend == "bm25":
        return Bm25InProcessLexical(source)
    return PostgresFtsLexical(source)
