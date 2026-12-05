from __future__ import annotations

import pytest
from pydantic import ValidationError

from citerag.settings import Settings


def test_auth_required_needs_hashes() -> None:
    with pytest.raises(ValidationError):
        Settings(auth_required=True, api_key_hashes="", embedding_provider="fake")


def test_valid_hash_and_constant_time_lookup() -> None:
    digest = Settings.hash_api_key("secret")
    settings = Settings(auth_required=True, api_key_hashes=digest, embedding_provider="fake")
    assert digest in settings.api_key_hash_set


def test_invalid_hash_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(auth_required=False, api_key_hashes="not-a-hash", embedding_provider="fake")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"chunk_overlap_pct": 1.0},
        {"chunk_size_tokens": 10},
        {"semantic_min_tokens": 400, "semantic_max_tokens": 400},
        {"embedding_dim": 0},
        {"default_top_k": 0},
        {"rerank_n": 0},
        {"dense_candidate_k": 0},
        {"weighted_dense_weight": 1.5},
        {"max_usd_per_day": -1},
        {"log_level": "LOUD"},
    ],
)
def test_invalid_settings_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Settings(auth_required=False, embedding_provider="fake", **kwargs)


def test_hosted_embeddings_need_key() -> None:
    with pytest.raises(ValidationError):
        Settings(auth_required=False, embedding_provider="hosted")


def test_anthropic_generator_needs_key() -> None:
    with pytest.raises(ValidationError):
        Settings(auth_required=False, embedding_provider="fake", generator_provider="anthropic")


def test_secret_values_are_not_empty_when_configured() -> None:
    settings = Settings(
        auth_required=False,
        embedding_provider="hosted",
        hosted_embedding_api_key="hosted-key",
        anthropic_api_key="anthropic-key",
        generator_provider="anthropic",
    )
    assert "hosted-key" in settings.secret_values
    assert "anthropic-key" in settings.secret_values


def test_sync_database_url_is_derived() -> None:
    settings = Settings(
        auth_required=False,
        embedding_provider="fake",
        database_url="postgresql+asyncpg://u:p@host:5432/db",
    )
    assert "asyncpg" not in settings.sync_database_url
    assert settings.sync_database_url.startswith("postgresql+psycopg://")
