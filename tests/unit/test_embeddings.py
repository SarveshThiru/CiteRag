"""Embedding provider behavior with fake models and a mocked HTTP transport."""

from __future__ import annotations

import json

import httpx
import numpy as np
import pytest

from citerag import embeddings
from citerag.settings import Settings


class FakeSentenceTransformer:
    def __init__(self, dim: int = 3) -> None:
        self.dim = dim
        self.calls: list[list[str]] = []

    def encode(self, texts: list[str], **_: object) -> np.ndarray:
        self.calls.append(list(texts))
        return np.tile(np.array([1.0, 0.0, 0.0], dtype=np.float32), (len(texts), 1))


def provider_with_fake_model(
    tmp_path: object, *, prefix: str = ""
) -> tuple[embeddings.LocalEmbeddingProvider, FakeSentenceTransformer]:
    provider = embeddings.LocalEmbeddingProvider(
        "fake-local",
        3,
        batch_size=2,
        cache_dir=tmp_path,
        query_prefix=prefix,  # type: ignore[arg-type]
    )
    model = FakeSentenceTransformer()
    provider._model = model
    return provider, model


async def test_local_provider_embeds_caches_and_prefixes_queries(tmp_path: object) -> None:
    provider, model = provider_with_fake_model(tmp_path, prefix="search: ")
    assert provider.ready is True

    first = await provider.embed_documents(["alpha", "beta"])
    assert len(first) == 2
    assert all(vector == [1.0, 0.0, 0.0] for vector in first)
    assert len(model.calls) == 1

    cached = await provider.embed_documents(["alpha", "beta"])
    assert cached == first
    assert len(model.calls) == 1, "second call must be served from the disk cache"

    await provider.embed_query("question")
    assert model.calls[-1] == ["search: question"]


async def test_local_provider_ignores_corrupt_or_misshapen_cache(tmp_path: object) -> None:
    provider, model = provider_with_fake_model(tmp_path)
    path = provider._cache_path("broken")
    assert path is not None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a numpy file")
    await provider.embed_documents(["broken"])
    assert len(model.calls) == 1

    provider._cache_put("broken", [9.0, 9.0])
    assert provider._cache_get("broken") is None, "shape mismatch must be a cache miss"
    await provider.embed_documents(["broken"])
    assert len(model.calls) == 2


async def test_local_provider_warmup_and_empty_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = embeddings.LocalEmbeddingProvider("fake-local", 3)
    assert provider.ready is False
    assert await provider.embed_documents([]) == []

    def fake_load() -> None:
        provider._model = FakeSentenceTransformer()

    monkeypatch.setattr(provider, "_load", fake_load)
    await provider.warmup()
    assert provider.ready is True
    await provider.warmup()
    assert provider.ready is True


def test_normalize_handles_zero_vector() -> None:
    zero = np.zeros(3, dtype=np.float32)
    assert embeddings._normalize(zero) == [0.0, 0.0, 0.0]


async def test_hosted_provider_batches_orders_and_validates_dimensions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[dict[str, object]] = []
    original_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        requests.append(payload)
        batch = payload["input"]
        data = [
            {"index": index, "embedding": [float(index + 1), 1.0, 0.0]}
            for index in reversed(range(len(batch)))
        ]
        return httpx.Response(200, json={"data": data})

    def client_factory(**kwargs: object) -> httpx.AsyncClient:
        return original_client(transport=httpx.MockTransport(handler), **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(embeddings.httpx, "AsyncClient", client_factory)
    provider = embeddings.HostedEmbeddingProvider(
        url="https://example.test/v1/embeddings",
        api_key="key",
        model_name="fake-hosted",
        dim=3,
        batch_size=2,
    )
    assert provider.ready is True

    vectors = await provider.embed_documents(["a", "b", "c"])
    assert len(vectors) == 3
    assert all(abs(sum(value * value for value in vector) - 1.0) < 1e-6 for vector in vectors)
    first_components = [vector[0] for vector in vectors]
    assert first_components == pytest.approx([0.7071068, 0.8944272, 0.7071068])
    assert [len(request["input"]) for request in requests] == [2, 1]  # type: ignore[arg-type]
    assert requests[0]["model"] == "fake-hosted"

    query = await provider.embed_query("a")
    assert query == pytest.approx([0.7071068, 0.7071068, 0.0])


async def test_hosted_provider_rejects_wrong_dimension(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_client = httpx.AsyncClient

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0, 0.0]}]})

    def client_factory(**kwargs: object) -> httpx.AsyncClient:
        return original_client(transport=httpx.MockTransport(handler), **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(embeddings.httpx, "AsyncClient", client_factory)
    provider = embeddings.HostedEmbeddingProvider(
        url="https://example.test", api_key="key", model_name="fake", dim=3
    )
    with pytest.raises(ValueError, match="dimension mismatch"):
        await provider.embed_documents(["text"])


def test_build_embedding_provider_selects_implementations() -> None:
    fake = embeddings.build_embedding_provider(
        Settings(auth_required=False, embedding_provider="fake", embedding_dim=8)
    )
    assert isinstance(fake, embeddings.FakeEmbeddingProvider)
    assert fake.dim == 8

    local = embeddings.build_embedding_provider(
        Settings(auth_required=False, embedding_provider="local")
    )
    assert isinstance(local, embeddings.LocalEmbeddingProvider)
