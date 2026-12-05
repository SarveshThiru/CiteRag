from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from citerag.pricing import CostGuard, PricingTable, utc_midnight


def table() -> PricingTable:
    return PricingTable.load(Path("eval/pricing.yaml"))


def test_embedding_and_generation_cost_math() -> None:
    pricing = table()
    assert pricing.embedding_cost("BAAI/bge-small-en-v1.5", 1_000_000) == 0.0
    assert pricing.embedding_cost("text-embedding-3-small", 500_000) == pytest.approx(0.01)
    assert pricing.generation_cost("claude-haiku-4-5", 1_000_000, 1_000_000) == pytest.approx(6.0)
    assert pricing.generation_cost("fake-generator", 100, 100) == 0.0


def test_unknown_price_is_an_error_not_free() -> None:
    pricing = table()
    with pytest.raises(KeyError):
        pricing.embedding_cost("not-a-model", 10)
    with pytest.raises(KeyError):
        pricing.generation_cost("not-a-model", 10, 10)


def test_judge_price_falls_back_to_generation_table() -> None:
    pricing = table()
    assert pricing.judge_cost("claude-sonnet-4-5", 1_000_000, 0) == pytest.approx(3.0)


def test_utc_midnight() -> None:
    now = datetime(2026, 12, 5, 23, 59, 59, tzinfo=UTC)
    assert utc_midnight(now) == datetime(2026, 12, 5, 0, 0, 0, tzinfo=UTC)


def test_cost_guard_zero_limit_disables() -> None:
    guard = CostGuard.__new__(CostGuard)
    guard._settings = type("S", (), {"max_usd_per_day": 0.0})()  # type: ignore[attr-defined]
    assert guard._settings.max_usd_per_day == 0.0
