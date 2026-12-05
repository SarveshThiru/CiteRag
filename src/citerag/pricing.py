"""Configurable price table and daily spend circuit breaker."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from citerag.db import Database
from citerag.errors import CostLimitError
from citerag.repository import ChunkRepository
from citerag.settings import Settings


class ModelPrice(BaseModel):
    input_per_mtok: float = Field(ge=0)
    output_per_mtok: float = Field(default=0.0, ge=0)


class PricingTable(BaseModel):
    version: int
    as_of: str
    source: str
    embedding: dict[str, ModelPrice]
    generation: dict[str, ModelPrice]
    judge: dict[str, ModelPrice] = Field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> PricingTable:
        if not path.exists():
            raise FileNotFoundError(f"pricing table not found: {path}")
        return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))

    @staticmethod
    def _cost(tokens: int, per_mtok: float) -> float:
        return tokens / 1_000_000.0 * per_mtok

    def embedding_cost(self, model: str, input_tokens: int) -> float:
        if model not in self.embedding:
            raise KeyError(f"no embedding price for {model!r}; add it to eval/pricing.yaml")
        return self._cost(input_tokens, self.embedding[model].input_per_mtok)

    def generation_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        if model not in self.generation:
            raise KeyError(f"no generation price for {model!r}; add it to eval/pricing.yaml")
        price = self.generation[model]
        return self._cost(input_tokens, price.input_per_mtok) + self._cost(
            output_tokens, price.output_per_mtok
        )

    def judge_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        price = self.judge.get(model) or self.generation.get(model)
        if price is None:
            raise KeyError(f"no judge price for {model!r}; add it to eval/pricing.yaml")
        return self._cost(input_tokens, price.input_per_mtok) + self._cost(
            output_tokens, price.output_per_mtok
        )


def utc_midnight(now: datetime | None = None) -> datetime:
    current = now or datetime.now(UTC)
    return current.replace(hour=0, minute=0, second=0, microsecond=0)


class CostGuard:
    def __init__(self, database: Database, settings: Settings) -> None:
        self._database = database
        self._settings = settings
        self._repo = ChunkRepository()

    async def check(self) -> float:
        if self._settings.max_usd_per_day <= 0:
            return 0.0
        async with self._database.session() as session:
            spent = float(await self._repo.cost_since(session, utc_midnight()))
        if spent >= self._settings.max_usd_per_day:
            raise CostLimitError(
                f"daily spend limit of ${self._settings.max_usd_per_day:.2f} reached"
            )
        return spent

    async def record(
        self,
        *,
        kind: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
    ) -> None:
        async with self._database.session() as session:
            await self._repo.record_usage(
                session,
                kind=kind,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=cost_usd,
            )
