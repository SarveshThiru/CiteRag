"""Shared pytest fixtures. Unit tests need no Docker; functional/integration use Postgres."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from testcontainers.postgres import PostgresContainer

from citerag.api import create_app
from citerag.db import Database, create_engine
from citerag.embeddings import FakeEmbeddingProvider
from citerag.generation import FakeGenerator
from citerag.rerank import IdentityReranker
from citerag.settings import Settings

ROOT = Path(__file__).resolve().parents[1]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        path = str(item.fspath)
        if "/integration/" in path:
            item.add_marker(pytest.mark.integration)
        elif "/functional/" in path:
            item.add_marker(pytest.mark.functional)


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    supplied = os.getenv("CITERAG_TEST_DATABASE_URL")
    if supplied:
        _run_migrations(supplied)
        yield supplied
        return
    with PostgresContainer("pgvector/pgvector:pg16", driver="asyncpg") as container:
        url = container.get_connection_url()
        _run_migrations(url)
        yield url


def _run_migrations(database_url: str) -> None:
    env = dict(os.environ)
    env["CITERAG_DATABASE_URL"] = database_url
    completed = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"alembic upgrade failed:\n{completed.stdout}\n{completed.stderr}")


@pytest.fixture(scope="session")
def db_engine(database_url: str) -> AsyncEngine:
    # Disposal is handled by pytest-asyncio's loop teardown.
    return create_async_engine(database_url, pool_size=20, max_overflow=20)


@pytest.fixture
async def clean_db(db_engine: AsyncEngine) -> None:
    async with db_engine.begin() as connection:
        await connection.execute(text("TRUNCATE documents, usage_events RESTART IDENTITY CASCADE"))


@pytest.fixture
def settings(database_url: str) -> Settings:
    return Settings(
        auth_required=False,
        api_key_hashes="",
        database_url=database_url,
        embedding_provider="fake",
        reranker_provider="identity",
        generator_provider="fake",
        embedding_cache_dir=None,
        max_usd_per_day=100.0,
        rate_limit_per_minute=10_000,
        rate_limit_burst=10_000,
        pricing_path=ROOT / "eval" / "pricing.yaml",
        baseline_path=ROOT / "eval" / "baseline.json",
        eval_results_dir=ROOT / "eval" / "results",
    )


@pytest.fixture
def fake_embeddings() -> FakeEmbeddingProvider:
    return FakeEmbeddingProvider()


@pytest.fixture
def fake_generator() -> FakeGenerator:
    return FakeGenerator()


@pytest.fixture
async def app(
    settings: Settings,
    clean_db: None,
    fake_embeddings: FakeEmbeddingProvider,
    fake_generator: FakeGenerator,
) -> AsyncIterator[object]:
    application = create_app(
        settings,
        embeddings=fake_embeddings,
        reranker=IdentityReranker(),
        generator=fake_generator,
    )
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def client(app: object) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)  # type: ignore[arg-type]
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def database(database_url: str) -> Database:
    return Database(create_engine(Settings(auth_required=False, database_url=database_url)))
