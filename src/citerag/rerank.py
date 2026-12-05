"""Cross-encoder re-ranking behind a Protocol, with an identity implementation for tests."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any, Protocol

from citerag.logging import get_logger
from citerag.settings import Settings

log = get_logger(__name__)


class Reranker(Protocol):
    name: str

    @property
    def ready(self) -> bool: ...

    async def warmup(self) -> None: ...

    async def rerank(
        self, query: str, candidates: Sequence[tuple[str, str]]
    ) -> list[tuple[str, float]]: ...


class IdentityReranker:
    name = "identity"

    @property
    def ready(self) -> bool:
        return True

    async def warmup(self) -> None:
        return None

    async def rerank(
        self, _query: str, candidates: Sequence[tuple[str, str]]
    ) -> list[tuple[str, float]]:
        return [(chunk_id, 1.0 / (rank + 1)) for rank, (chunk_id, _) in enumerate(candidates)]


class CrossEncoderReranker:
    def __init__(
        self,
        model_name: str,
        *,
        max_length: int = 512,
        batch_size: int = 32,
    ) -> None:
        self.name = model_name
        self._max_length = max_length
        self._batch_size = batch_size
        self._model: Any = None
        self._load_lock = asyncio.Lock()

    @property
    def ready(self) -> bool:
        return self._model is not None

    async def warmup(self) -> None:
        async with self._load_lock:
            if self._model is None:
                await asyncio.to_thread(self._load)

    def _load(self) -> None:
        from sentence_transformers import CrossEncoder  # noqa: PLC0415 - lazy heavy import

        log.info("loading_reranker_model", extra={"model": self.name})
        self._model = CrossEncoder(self.name, max_length=self._max_length, device="cpu")

    def _predict_sync(
        self, query: str, candidates: Sequence[tuple[str, str]]
    ) -> list[tuple[str, float]]:
        if not candidates:
            return []
        model = self._model
        if model is None:
            raise RuntimeError("reranker model not loaded")
        pairs = [(query, text) for _, text in candidates]
        scores = model.predict(pairs, batch_size=self._batch_size, show_progress_bar=False).tolist()
        ranked = [
            (chunk_id, float(score))
            for (chunk_id, _), score in zip(candidates, scores, strict=True)
        ]
        return sorted(ranked, key=lambda pair: (-pair[1], pair[0]))

    async def rerank(
        self, query: str, candidates: Sequence[tuple[str, str]]
    ) -> list[tuple[str, float]]:
        await self.warmup()
        return await asyncio.to_thread(self._predict_sync, query, list(candidates))


def build_reranker(settings: Settings) -> Reranker:
    if settings.reranker_provider == "identity":
        return IdentityReranker()
    return CrossEncoderReranker(
        settings.reranker_model,
        max_length=settings.reranker_max_length,
        batch_size=settings.rerank_batch_size,
    )
