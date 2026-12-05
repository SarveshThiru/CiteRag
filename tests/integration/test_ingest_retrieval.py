"""Integration tests: ingestion offsets/idempotency and retrieval stage toggles against Postgres."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from citerag.api import create_app
from citerag.db import Database
from citerag.embeddings import FakeEmbeddingProvider
from citerag.generation import FakeGenerator
from citerag.ingest import IngestService
from citerag.rerank import IdentityReranker
from citerag.retrieval import RetrievalService
from citerag.schemas import SearchRequest
from citerag.settings import Settings

pytestmark = pytest.mark.integration

DOC_A = """# Indexes

PostgreSQL provides several index types: B-tree, Hash, GiST, SP-GiST, GIN, and BRIN.
By default, CREATE INDEX creates B-tree indexes. A partial index covers a subset of a
table, defined by the predicate of the partial index.

## Multicolumn

A multicolumn B-tree index is most efficient when constraints apply to leading columns.
"""

DOC_B = """# Full text search

Full text search uses tsvector documents and tsquery queries. GIN indexes are the
preferred text search index type.
"""

DOC_C = """# Transactions

Transactions use MVCC snapshots and row-level locks.
"""


def make_service(
    database: Database, embeddings: FakeEmbeddingProvider, settings: Settings
) -> IngestService:
    return IngestService(database=database, embeddings=embeddings, settings=settings)


async def chunk_rows(database: Database, doc_id: str) -> list[tuple[str, int, int, int, str]]:
    async with database.session() as session:
        rows = await session.execute(
            text(
                "select text, char_start, char_end, token_count, section_path "
                "from chunks where doc_id = :doc_id order by index_name, ordinal"
            ),
            {"doc_id": doc_id},
        )
        return [(row[0], row[1], row[2], row[3], row[4]) for row in rows]


async def test_ingest_offsets_idempotency_and_metadata(
    clean_db: None,
    database: Database,
    fake_embeddings: FakeEmbeddingProvider,
    settings: Settings,
) -> None:
    chunked = settings.model_copy(
        update={"chunk_size_tokens": 50, "chunk_overlap_pct": 0.0, "auth_required": False}
    )
    service = make_service(database, fake_embeddings, chunked)
    body = (DOC_A + "\nUnicode probe: naïve café 漢字.\n" + DOC_A).encode("utf-8")

    first = await service.ingest_bytes(
        filename="indexes.md", data=body, index_name="fixed", strategy="fixed"
    )
    assert first.status == "created"
    assert first.chunks_created > 1

    second = await service.ingest_bytes(
        filename="indexes.md", data=body, index_name="fixed", strategy="fixed"
    )
    assert second.status == "unchanged"
    assert second.chunks_created == 0

    async with database.session() as session:
        raw = await session.scalar(
            text("select raw_text from documents where doc_id = :doc_id"),
            {"doc_id": first.doc_id},
        )
        content_hash = await session.scalar(
            text("select content_hash from documents where doc_id = :doc_id"),
            {"doc_id": first.doc_id},
        )
    rows = await chunk_rows(database, first.doc_id)
    assert len(rows) == first.chunks_created
    assert content_hash is not None
    for chunk_text, char_start, char_end, token_count, section_path in rows:
        assert raw[char_start:char_end] == chunk_text
        assert chunk_text.strip()
        assert token_count > 0
        assert section_path.startswith("Indexes")
    assert rows[0][1] == 0
    starts = [row[1] for row in rows]
    assert starts == sorted(starts)


async def test_changed_document_rebuilds_only_the_requested_index(
    clean_db: None,
    database: Database,
    fake_embeddings: FakeEmbeddingProvider,
    settings: Settings,
) -> None:
    service = make_service(database, fake_embeddings, settings)
    first = await service.ingest_bytes(
        filename="rechunk.md", data=DOC_A.encode(), index_name="fixed", strategy="fixed"
    )
    same = await service.ingest_bytes(
        filename="rechunk.md", data=DOC_A.encode(), index_name="semantic", strategy="semantic"
    )
    assert same.doc_id == first.doc_id
    async with database.session() as session:
        fixed_before = await session.scalar(
            text("select count(*) from chunks where doc_id = :doc_id and index_name = 'fixed'"),
            {"doc_id": first.doc_id},
        )
        semantic_before = await session.scalar(
            text("select count(*) from chunks where doc_id = :doc_id and index_name = 'semantic'"),
            {"doc_id": first.doc_id},
        )
    assert fixed_before
    assert semantic_before

    changed = await service.ingest_bytes(
        filename="rechunk.md",
        data=(DOC_A + "\nA changed paragraph forces re-chunking.\n").encode(),
        index_name="fixed",
        strategy="fixed",
    )
    assert changed.status == "updated"
    async with database.session() as session:
        fixed_after = await session.scalar(
            text("select count(*) from chunks where doc_id = :doc_id and index_name = 'fixed'"),
            {"doc_id": first.doc_id},
        )
        semantic_after = await session.scalar(
            text("select count(*) from chunks where doc_id = :doc_id and index_name = 'semantic'"),
            {"doc_id": first.doc_id},
        )
    assert fixed_after
    assert fixed_after >= 1
    assert semantic_after == 0, "stale index chunks must not survive a content change"

    rebuilt = await service.ingest_bytes(
        filename="rechunk.md",
        data=(DOC_A + "\nA changed paragraph forces re-chunking.\n").encode(),
        index_name="semantic",
        strategy="semantic",
    )
    assert rebuilt.chunks_created >= 1


async def test_retrieval_stage_toggles_and_backends(
    clean_db: None,
    database: Database,
    fake_embeddings: FakeEmbeddingProvider,
    settings: Settings,
) -> None:
    service = make_service(database, fake_embeddings, settings)
    for name, body in (
        ("indexes.md", DOC_A),
        ("fts.md", DOC_B),
        ("transactions.md", DOC_C),
    ):
        await service.ingest_bytes(
            filename=name, data=body.encode(), index_name="fixed", strategy="fixed"
        )

    retrieval = RetrievalService(
        database=database,
        embeddings=fake_embeddings,
        reranker=IdentityReranker(),
        settings=settings,
    )

    dense = await retrieval.search(
        SearchRequest(
            query="partial index",
            index_name="fixed",
            dense=True,
            lexical=False,
            rerank=False,
        )
    )
    assert dense.results
    assert dense.stage_counts["dense"] > 0
    assert dense.stage_counts["lexical"] == 0
    assert all(result.lexical_rank is None for result in dense.results)
    assert all(result.dense_rank is not None for result in dense.results)

    lexical = await retrieval.search(
        SearchRequest(
            query="partial index",
            index_name="fixed",
            dense=False,
            lexical=True,
            rerank=False,
        )
    )
    assert lexical.results
    assert lexical.stage_counts["dense"] == 0
    assert lexical.stage_counts["lexical"] > 0
    assert all(result.dense_rank is None for result in lexical.results)
    assert all(result.lexical_rank is not None for result in lexical.results)

    bm25 = await retrieval.search(
        SearchRequest(
            query="tsquery",
            index_name="fixed",
            dense=False,
            lexical=True,
            lexical_backend="bm25",
            rerank=False,
        )
    )
    assert bm25.stage_counts["lexical"] > 0

    reranked = await retrieval.search(
        SearchRequest(
            query="partial index",
            index_name="fixed",
            fusion="weighted",
            rerank=True,
            rerank_n=10,
            top_k=3,
        )
    )
    assert reranked.rerank is True
    assert reranked.fusion == "weighted"
    assert 1 <= len(reranked.results) <= 3
    assert all(result.rerank_score is not None for result in reranked.results)
    assert [result.final_rank for result in reranked.results] == list(
        range(1, len(reranked.results) + 1)
    )


async def test_dense_search_plan_uses_hnsw_index(
    clean_db: None,
    database: Database,
    fake_embeddings: FakeEmbeddingProvider,
    settings: Settings,
) -> None:
    service = make_service(database, fake_embeddings, settings)
    ingested = await service.ingest_bytes(
        filename="hnsw.md", data=DOC_A.encode(), index_name="fixed", strategy="fixed"
    )
    async with database.session() as session:
        # A toy table makes the planner prefer a filter+sort; add bulk rows so the
        # vector index is the realistic choice, as it is for the real corpus.
        await session.execute(
            text(
                "INSERT INTO chunks (chunk_id, doc_id, index_name, strategy, ordinal, text, "
                "token_count, char_start, char_end, section_path, embedding) "
                "SELECT 'synth' || lpad(i::text, 6, '0'), :doc_id, 'fixed', 'fixed', "
                "10000 + i, 'synthetic chunk ' || i, 4, 0, 10, 'Topic', "
                "array_fill(0.01::real, ARRAY[384])::vector "
                "FROM generate_series(1, 500) AS i"
            ),
            {"doc_id": ingested.doc_id},
        )
        await session.execute(text("ANALYZE chunks"))
    vector = (
        "[" + ",".join(f"{value:.6f}" for value in await fake_embeddings.embed_query("index")) + "]"
    )
    async with database.session() as session:
        await session.execute(text("SET LOCAL enable_seqscan = off"))
        rows = await session.execute(
            text(
                "EXPLAIN SELECT chunk_id FROM chunks WHERE index_name = 'fixed' "
                "ORDER BY embedding <=> CAST(CAST(:vec AS text) AS vector) LIMIT 5"
            ),
            {"vec": vector},
        )
        plan = "\n".join(str(row[0]) for row in rows)
    assert "ix_chunks_embedding_hnsw" in plan, plan


async def test_ten_document_fixture_survives_fifty_parallel_hybrid_searches(
    clean_db: None,
    database: Database,
    fake_embeddings: FakeEmbeddingProvider,
    settings: Settings,
) -> None:
    service = make_service(database, fake_embeddings, settings)
    for index in range(10):
        body = (
            f"# Topic {index}\n\nDocument {index} discusses token{index} and PostgreSQL. "
            "A partial index covers a subset of a table. "
            "B-tree indexes are the default index type.\n"
        )
        await service.ingest_bytes(
            filename=f"doc{index}.md", data=body.encode(), index_name="fixed", strategy="fixed"
        )
    retrieval = RetrievalService(
        database=database,
        embeddings=fake_embeddings,
        reranker=IdentityReranker(),
        settings=settings,
    )
    requests = [
        SearchRequest(
            query=("partial index" if index % 2 == 0 else "token5 b-tree"),
            index_name="fixed",
            top_k=3,
            rerank=index % 3 == 0,
            rerank_n=10,
        )
        for index in range(50)
    ]
    outcomes = await asyncio.gather(*(retrieval.search(request) for request in requests))
    assert len(outcomes) == 50
    assert all(outcome.results for outcome in outcomes)
    assert all(outcome.stage_counts["fused"] > 0 for outcome in outcomes)


async def test_pool_recovers_after_terminated_connections(
    clean_db: None,
    database: Database,
    db_engine: AsyncEngine,
    fake_embeddings: FakeEmbeddingProvider,
    settings: Settings,
) -> None:
    service = make_service(database, fake_embeddings, settings)
    await service.ingest_bytes(
        filename="reconnect.md", data=DOC_A.encode(), index_name="fixed", strategy="fixed"
    )
    retrieval = RetrievalService(
        database=database,
        embeddings=fake_embeddings,
        reranker=IdentityReranker(),
        settings=settings,
    )
    first = await retrieval.search(SearchRequest(query="partial index", rerank=False))
    assert first.results

    async with database.session() as session:
        target_pid = await session.scalar(text("SELECT pg_backend_pid()"))
    async with db_engine.connect() as killer:
        await killer.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": target_pid})
        await killer.commit()
    await asyncio.sleep(0.2)

    recovered = await retrieval.search(SearchRequest(query="partial index", rerank=False))
    assert recovered.results


async def test_readyz_reports_database_failure(
    settings: Settings, fake_embeddings: FakeEmbeddingProvider, clean_db: None
) -> None:
    broken = settings.model_copy(
        update={
            "database_url": "postgresql+asyncpg://citerag:citerag@127.0.0.1:1/citerag",
            "auth_required": False,
        }
    )
    application = create_app(
        broken,
        embeddings=fake_embeddings,
        reranker=IdentityReranker(),
        generator=FakeGenerator(),
    )
    async with application.router.lifespan_context(application):
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            assert (await client.get("/healthz")).status_code == 200
            ready = await client.get("/readyz")
            assert ready.status_code == 503
            assert ready.json()["status"] == "not_ready"
            assert ready.json()["checks"]["database"] is False
