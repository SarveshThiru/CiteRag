"""Functional API tests over ASGI with fake models; no downloads or external services."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI

from citerag.api import create_app
from citerag.embeddings import FakeEmbeddingProvider
from citerag.generation import FakeGenerator
from citerag.rerank import IdentityReranker
from citerag.settings import Settings

pytestmark = pytest.mark.functional

DOC = """# Indexes

PostgreSQL provides several index types: B-tree, Hash, GiST, SP-GiST, GIN, and BRIN.
By default, the CREATE INDEX command creates B-tree indexes, which fit the most common
situations.

A partial index is an index built over a subset of a table; the subset is defined by a
conditional expression called the predicate of the partial index.
"""


@asynccontextmanager
async def custom_client(
    settings: Settings, generator: FakeGenerator | None = None
) -> AsyncIterator[httpx.AsyncClient]:
    application: FastAPI = create_app(
        settings,
        embeddings=FakeEmbeddingProvider(),
        reranker=IdentityReranker(),
        generator=generator or FakeGenerator(),
    )
    async with application.router.lifespan_context(application):
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


async def ingest(
    client: httpx.AsyncClient,
    *,
    name: str = "indexes.md",
    text: str = DOC,
    index_name: str = "fixed",
    strategy: str = "fixed",
    source_url: str | None = None,
) -> httpx.Response:
    data = {"strategy": strategy, "index_name": index_name}
    if source_url is not None:
        data["source_url"] = source_url
    return await client.post(
        "/ingest",
        files={"file": (name, text.encode("utf-8"), "text/markdown")},
        data=data,
    )


async def test_health_readiness_and_openapi(client: httpx.AsyncClient) -> None:
    health = await client.get("/healthz")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = await client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json()["checks"] == {
        "database": True,
        "embedding_model": True,
        "reranker": True,
    }

    schema = (await client.get("/openapi.json")).json()
    assert {"/search", "/answer", "/ingest"} <= set(schema["paths"])
    assert "post" in schema["paths"]["/answer"]


async def test_search_validation_errors_are_typed(client: httpx.AsyncClient) -> None:
    empty = await client.post("/search", json={"query": "   "})
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "validation_error"

    no_retriever = await client.post(
        "/search", json={"query": "index", "dense": False, "lexical": False}
    )
    assert no_retriever.status_code == 422

    unknown_field = await client.post("/search", json={"query": "index", "rogue": 1})
    assert unknown_field.status_code == 422

    bad_rerank = await client.post("/search", json={"query": "index", "top_k": 5, "rerank_n": 2})
    assert bad_rerank.status_code == 422


async def test_ingest_then_search_and_answer_roundtrip(client: httpx.AsyncClient) -> None:
    created = await ingest(client)
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["status"] == "created"
    assert body["chunks_created"] >= 1
    assert body["index_name"] == "fixed"

    search = await client.post(
        "/search",
        json={
            "query": "What is a partial index?",
            "index_name": "fixed",
            "top_k": 3,
            "rerank": False,
        },
    )
    assert search.status_code == 200, search.text
    payload = search.json()
    assert payload["stage_counts"]["returned"] >= 1
    assert payload["latency_ms"]["total_ms"] > 0
    top = payload["results"][0]
    assert top["final_rank"] == 1
    assert top["dense_rank"] is not None
    assert top["lexical_rank"] is not None
    assert "partial index" in top["text"].lower()
    assert 0 <= top["char_start"] < top["char_end"]

    answer = await client.post(
        "/answer",
        json={"query": "What is a partial index?", "index_name": "fixed", "top_k": 3},
    )
    assert answer.status_code == 200, answer.text
    result = answer.json()
    assert result["abstained"] is False
    assert result["citation_validity_rate"] == 1.0
    assert result["uncited_sentence_count"] == 0
    assert result["citations"], "answer must include citation metadata"
    citation = result["citations"][0]
    assert citation["chunk_id"] in result["answer"]
    assert citation["quote_span"]["quote"]
    assert result["usage"]["generator_model"] == "fake-generator"


async def test_ingest_is_idempotent_and_rechunks_changed_documents(
    client: httpx.AsyncClient,
) -> None:
    first = await ingest(client)
    assert first.json()["status"] == "created"

    second = await ingest(client)
    assert second.status_code == 200
    assert second.json()["status"] == "unchanged"
    assert second.json()["chunks_created"] == 0

    changed = await ingest(client, text=DOC + "\nAn added paragraph changes the document.\n")
    assert changed.status_code == 200
    assert changed.json()["status"] == "updated"
    assert changed.json()["chunks_created"] >= 1


async def test_both_indices_can_coexist_for_the_same_document(
    client: httpx.AsyncClient,
) -> None:
    assert (await ingest(client, index_name="fixed", strategy="fixed")).status_code == 200
    semantic = await ingest(client, index_name="semantic", strategy="semantic")
    assert semantic.status_code == 200, semantic.text

    for index_name in ("fixed", "semantic"):
        response = await client.post(
            "/search",
            json={"query": "partial index", "index_name": index_name, "rerank": False},
        )
        assert response.status_code == 200
        assert response.json()["stage_counts"]["returned"] >= 1


async def test_invalid_citation_is_stripped_and_retried(settings: Settings, clean_db: None) -> None:
    async with custom_client(settings, FakeGenerator(invalid_citation=True)) as client:
        assert (await ingest(client)).status_code == 200
        response = await client.post(
            "/answer", json={"query": "What is a partial index?", "index_name": "fixed"}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["retried"] is True
        assert body["invalid_citation"] is True
        assert "deadbeef" not in body["answer"]
        assert body["citation_validity_rate"] < 1.0
        assert body["uncited_sentence_count"] >= 1


async def test_abstains_when_generator_finds_no_support(settings: Settings, clean_db: None) -> None:
    async with custom_client(settings, FakeGenerator(abstain=True)) as client:
        assert (await ingest(client)).status_code == 200
        response = await client.post(
            "/answer", json={"query": "What is a partial index?", "index_name": "fixed"}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["abstained"] is True
        assert body["citations"] == []
        assert body["uncited_sentence_count"] == 0


async def test_ingest_rejects_unsupported_files_and_non_http_sources(
    client: httpx.AsyncClient,
) -> None:
    bad_file = await ingest(client, name="payload.exe", text="MZ")
    assert bad_file.status_code == 400
    assert bad_file.json()["error"]["code"] == "invalid_document"

    bad_url = await ingest(client, source_url="file:///etc/passwd")
    assert bad_url.status_code == 400
    assert bad_url.json()["error"]["code"] == "invalid_source_url"

    accepted_url = await ingest(
        client, name="url.md", source_url="https://www.postgresql.org/docs/16/indexes.html"
    )
    assert accepted_url.status_code == 200, accepted_url.text
    assert accepted_url.json()["status"] == "created"


async def test_request_id_is_echoed_or_replaced(client: httpx.AsyncClient) -> None:
    echoed = await client.get("/healthz", headers={"X-Request-ID": "trace-abc_123"})
    assert echoed.headers["x-request-id"] == "trace-abc_123"

    replaced = await client.get("/healthz", headers={"X-Request-ID": "bad id!"})
    assert replaced.headers["x-request-id"] != "bad id!"
    assert len(replaced.headers["x-request-id"]) == 32


async def test_metrics_exposes_prometheus_text(client: httpx.AsyncClient) -> None:
    await client.get("/healthz")
    metrics = await client.get("/metrics")
    assert metrics.status_code == 200
    assert "citerag_http_requests_total" in metrics.text


async def test_unlimited_db_search_returns_empty_not_error(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/search", json={"query": "anything", "index_name": "fixed", "rerank": False}
    )
    assert response.status_code == 200
    assert response.json()["results"] == []

    answer = await client.post("/answer", json={"query": "anything", "index_name": "fixed"})
    assert answer.status_code == 200
    assert answer.json()["abstained"] is True
    assert answer.json()["citations"] == []
