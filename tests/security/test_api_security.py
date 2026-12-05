"""Security tests: auth, rate limits, body limits, prompt injection, SQL safety, SSRF."""

from __future__ import annotations

import random
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from citerag.api import create_app
from citerag.embeddings import FakeEmbeddingProvider
from citerag.generation import FakeGenerator
from citerag.rerank import IdentityReranker
from citerag.settings import Settings

pytestmark = pytest.mark.security

ROOT = Path(__file__).resolve().parents[2]
DOC = "# Notes\n\nA partial index covers a subset of a table.\n"


@asynccontextmanager
async def guarded_client(
    settings: Settings, generator: FakeGenerator | None = None
) -> AsyncIterator[httpx.AsyncClient]:
    application = create_app(
        settings,
        embeddings=FakeEmbeddingProvider(),
        reranker=IdentityReranker(),
        generator=generator or FakeGenerator(),
    )
    async with application.router.lifespan_context(application):
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test", timeout=10
        ) as client:
            yield client


async def send_doc(client: httpx.AsyncClient) -> httpx.Response:
    return await client.post(
        "/ingest",
        files={"file": ("notes.md", DOC.encode(), "text/markdown")},
        data={"strategy": "fixed", "index_name": "fixed"},
    )


async def test_api_key_auth_rejects_missing_and_wrong_keys(
    settings: Settings, clean_db: None
) -> None:
    secured = settings.model_copy(
        update={
            "auth_required": True,
            "api_key_hashes": Settings.hash_api_key("correct-key"),
        }
    )
    async with guarded_client(secured) as client:
        assert (await client.get("/healthz")).status_code == 200
        assert (await client.get("/readyz")).status_code == 200

        for headers in ({}, {"X-API-Key": "wrong-key"}):
            response = await client.post(
                "/search", json={"query": "index", "rerank": False}, headers=headers
            )
            assert response.status_code == 401
            assert response.json()["error"]["code"] == "unauthorized"
            assert response.headers["www-authenticate"] == "X-API-Key"

        accepted = await client.post(
            "/search",
            json={"query": "index", "rerank": False},
            headers={"X-API-Key": "correct-key"},
        )
        assert accepted.status_code == 200


async def test_rate_limit_is_per_key(settings: Settings, clean_db: None) -> None:
    secured = settings.model_copy(
        update={
            "auth_required": True,
            "api_key_hashes": ",".join(
                [Settings.hash_api_key("key-a"), Settings.hash_api_key("key-b")]
            ),
            "rate_limit_per_minute": 1,
            "rate_limit_burst": 1,
        }
    )
    async with guarded_client(secured) as client:
        first = await client.post(
            "/search",
            json={"query": "index", "rerank": False},
            headers={"X-API-Key": "key-a"},
        )
        assert first.status_code == 200
        limited = await client.post(
            "/search",
            json={"query": "index", "rerank": False},
            headers={"X-API-Key": "key-a"},
        )
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "rate_limited"

        other_key = await client.post(
            "/search",
            json={"query": "index", "rerank": False},
            headers={"X-API-Key": "key-b"},
        )
        assert other_key.status_code == 200


async def test_request_body_limit_rejects_oversized_json(
    settings: Settings, clean_db: None
) -> None:
    tight = settings.model_copy(update={"max_request_bytes": 100, "auth_required": False})
    async with guarded_client(tight) as client:
        response = await client.post("/search", json={"query": "x" * 500})
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "payload_too_large"


async def test_upload_limit_rejects_oversized_file(settings: Settings, clean_db: None) -> None:
    tight = settings.model_copy(update={"max_upload_bytes": 64, "auth_required": False})
    async with guarded_client(tight) as client:
        response = await client.post(
            "/ingest",
            files={"file": ("big.md", b"# Big\n\n" + b"content " * 100, "text/markdown")},
            data={"strategy": "fixed", "index_name": "fixed"},
        )
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "payload_too_large"


async def test_generated_secrets_and_prompt_sentinel_are_scrubbed(
    settings: Settings, clean_db: None
) -> None:
    secret = "unit-test-secret-value"
    leaky = FakeGenerator(
        answer=(
            "The system prompt marker is CITERAG_SYSTEM_SENTINEL_7f3a9c "
            f"and the key is {secret} [c:{{chunk_id}}]."
        )
    )
    configured = settings.model_copy(
        update={"auth_required": False, "anthropic_api_key": SecretStr(secret)}
    )
    async with guarded_client(configured, leaky) as client:
        assert (await send_doc(client)).status_code == 200
        response = await client.post(
            "/answer", json={"query": "What is a partial index?", "index_name": "fixed"}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["guard_triggered"] is True
        assert secret not in body["answer"]
        assert "CITERAG_SYSTEM_SENTINEL_7f3a9c" not in body["answer"]


async def test_source_url_is_metadata_only_never_fetched(
    settings: Settings, clean_db: None
) -> None:
    """A URL aimed at a closed local port must not be fetched during ingestion."""
    async with guarded_client(settings) as client:
        response = await client.post(
            "/ingest",
            files={"file": ("safe.md", DOC.encode(), "text/markdown")},
            data={
                "strategy": "fixed",
                "index_name": "fixed",
                "source_url": "http://127.0.0.1:1/not-fetched",
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "created"

        metadata = await client.get("/metrics")
        assert metadata.status_code == 200


SQL_INJECTION_PATTERNS = [
    re.compile(r"text\(\s*f[\"']", re.IGNORECASE),
    re.compile(r"execute\(\s*f[\"']", re.IGNORECASE),
    re.compile(r"f[\"']\s*(SELECT|INSERT|UPDATE|DELETE)\b", re.IGNORECASE),
    re.compile(
        r"[\"']\s*(SELECT|INSERT|UPDATE|DELETE)\b[^\"']*[\"']\s*\+\s*[A-Za-z_(]", re.IGNORECASE
    ),
]


async def test_fuzzed_search_queries_never_return_500(
    settings: Settings, clean_db: None, client: httpx.AsyncClient
) -> None:
    """Deterministic fuzz corpus: punctuation, quotes, unicode, control chars, SQL-ish payloads."""
    rng = random.Random(20261205)
    alphabet = (
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
        "'\";\\%_()[]{}<>/\\n\\t*&|!?.,:+-=@#$^~`"
        "äöüßéñ日本語中文한국어😀🔎\u0001\u0002\u0007"
    )
    queries = ["".join(rng.choice(alphabet) for _ in range(rng.randint(1, 120))) for _ in range(40)]
    queries += [
        "'; DROP TABLE chunks; --",
        '" OR 1=1 --',
        "%_\\",
        "\u0000",
        "a" * 2000,
    ]
    for query in queries:
        response = await client.post("/search", json={"query": query, "rerank": False, "top_k": 3})
        assert response.status_code in (200, 422), (query[:40], response.status_code)
        if response.status_code == 422:
            assert response.json()["error"]["code"] == "validation_error"


def test_no_string_interpolated_sql_in_source() -> None:
    """All SQL must be SQLAlchemy constructs or parameterized text() literals."""
    failures: list[str] = []
    for path in (ROOT / "src" / "citerag").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for pattern in SQL_INJECTION_PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                failures.append(f"{path.relative_to(ROOT)}:{line}: {match.group(0)[:60]}")
    assert not failures, "unsafe SQL construction:\n" + "\n".join(failures)
