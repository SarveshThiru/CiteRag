"""Embedding providers behind a Protocol (ADR-010). Local is the default; hosted is optional."""

from __future__ import annotations

import asyncio
import hashlib
import re
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

import httpx
import numpy as np

from citerag.logging import get_logger
from citerag.settings import Settings

log = get_logger(__name__)


class EmbeddingProvider(Protocol):
    model_name: str
    dim: int

    @property
    def ready(self) -> bool: ...

    async def warmup(self) -> None: ...

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


def _normalize(vector: np.ndarray[Any, np.dtype[np.float32]]) -> list[float]:
    norm = float(np.linalg.norm(vector))
    if norm > 0:
        vector = vector / norm
    return [float(value) for value in vector.tolist()]


class FakeEmbeddingProvider:
    """Deterministic hashed bag-of-words. Used by functional/security tests; never in eval."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim
        self.model_name = "fake-hash-v1"

    @property
    def ready(self) -> bool:
        return True

    async def warmup(self) -> None:
        return None

    def _embed(self, text: str) -> list[float]:
        vector = np.zeros(self.dim, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9_]+", text.lower())
        for token in tokens:
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        return _normalize(vector)

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class LocalEmbeddingProvider:
    """sentence-transformers on CPU, normalized, with an on-disk document embedding cache."""

    def __init__(
        self,
        model_name: str,
        dim: int,
        *,
        batch_size: int = 32,
        cache_dir: Path | None = None,
        query_prefix: str = "",
    ) -> None:
        self.model_name = model_name
        self.dim = dim
        self._batch_size = batch_size
        self._cache_dir = cache_dir
        self._query_prefix = query_prefix
        self._model: Any = None
        self._load_lock = asyncio.Lock()
        self._cache_lock = threading.Lock()

    @property
    def ready(self) -> bool:
        return self._model is not None

    async def warmup(self) -> None:
        async with self._load_lock:
            if self._model is None:
                await asyncio.to_thread(self._load)

    def _load(self) -> None:
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415 - lazy heavy import

        log.info("loading_embedding_model", extra={"model": self.model_name})
        model = SentenceTransformer(self.model_name, device="cpu")
        dimension = int(model.get_embedding_dimension() or 0)
        if dimension != self.dim:
            raise ValueError(
                f"embedding model {self.model_name} has dimension {dimension}, expected {self.dim}"
            )
        self._model = model

    def _cache_path(self, text: str) -> Path | None:
        if self._cache_dir is None:
            return None
        digest = hashlib.sha256(f"{self.model_name}\x00{text}".encode()).hexdigest()
        slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", self.model_name)[-80:]
        return self._cache_dir / slug / digest[:2] / f"{digest}.npy"

    def _cache_get(self, text: str) -> list[float] | None:
        path = self._cache_path(text)
        if path is None or not path.exists():
            return None
        try:
            vector = np.load(path)
        except (OSError, ValueError):
            return None
        if vector.shape != (self.dim,):
            return None
        return [float(value) for value in vector.tolist()]

    def _cache_put(self, text: str, vector: list[float]) -> None:
        path = self._cache_path(text)
        if path is None:
            return
        with self._cache_lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            array = np.asarray(vector, dtype=np.float32)
            tmp = path.with_suffix(".tmp.npy")
            np.save(tmp, array)
            tmp.replace(path)

    def _embed_documents_sync(self, texts: Sequence[str]) -> list[list[float]]:
        cached: list[list[float] | None] = [self._cache_get(text) for text in texts]
        missing = [index for index, vector in enumerate(cached) if vector is None]
        if missing:
            model = self._model
            if model is None:
                raise RuntimeError("embedding model not loaded")
            matrix = model.encode(
                [texts[index] for index in missing],
                batch_size=self._batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            for slot, index in enumerate(missing):
                vector = [float(value) for value in matrix[slot].tolist()]
                cached[index] = vector
                self._cache_put(texts[index], vector)
        return [vector for vector in cached if vector is not None]

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        await self.warmup()
        return await asyncio.to_thread(self._embed_documents_sync, list(texts))

    async def embed_query(self, text: str) -> list[float]:
        await self.warmup()
        model = self._model
        if model is None:
            raise RuntimeError("embedding model not loaded")
        payload = f"{self._query_prefix}{text}" if self._query_prefix else text
        vector = await asyncio.to_thread(
            model.encode,
            [payload],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [float(value) for value in vector[0].tolist()]


class HostedEmbeddingProvider:
    """OpenAI-compatible embeddings endpoint (optional adapter)."""

    def __init__(
        self,
        *,
        url: str,
        api_key: str,
        model_name: str,
        dim: int,
        timeout_s: float = 15.0,
        batch_size: int = 64,
    ) -> None:
        self._url = url
        self._api_key = api_key
        self._batch_size = batch_size
        self.model_name = model_name
        self.dim = dim
        self._timeout = timeout_s
        self._ready = bool(api_key)

    @property
    def ready(self) -> bool:
        return self._ready

    async def warmup(self) -> None:
        return None

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        results: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for start in range(0, len(texts), self._batch_size):
                batch = list(texts[start : start + self._batch_size])
                response = await client.post(
                    self._url,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json={"model": self.model_name, "input": batch, "dimensions": self.dim},
                )
                response.raise_for_status()
                payload = response.json()
                rows = sorted(payload["data"], key=lambda row: row["index"])
                for row in rows:
                    vector = np.asarray(row["embedding"], dtype=np.float32)
                    if vector.shape != (self.dim,):
                        raise ValueError(f"hosted embedding dimension mismatch: {vector.shape}")
                    results.append(_normalize(vector))
        return results

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_documents([text])
        if not vectors:
            raise ValueError("hosted embedding returned no vector")
        return vectors[0]


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "fake":
        return FakeEmbeddingProvider(settings.embedding_dim)
    if settings.embedding_provider == "hosted":
        if not settings.hosted_embedding_api_key:
            raise ValueError("hosted embeddings require an API key")
        return HostedEmbeddingProvider(
            url=settings.hosted_embedding_url,
            api_key=settings.hosted_embedding_api_key.get_secret_value(),
            model_name=settings.hosted_embedding_model,
            dim=settings.embedding_dim,
            timeout_s=settings.hosted_embedding_timeout_s,
        )
    return LocalEmbeddingProvider(
        settings.embedding_model,
        settings.embedding_dim,
        batch_size=settings.embedding_batch_size,
        cache_dir=settings.embedding_cache_dir,
        query_prefix=settings.embedding_query_prefix,
    )
