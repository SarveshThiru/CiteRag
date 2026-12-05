"""Rank fusion: Reciprocal Rank Fusion (default) and weighted normalized scores (comparison)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from citerag.lexical import RankedId


@dataclass(frozen=True)
class FusedCandidate:
    chunk_id: str
    rank: int
    score: float
    dense_rank: int | None
    dense_score: float | None
    lexical_rank: int | None
    lexical_score: float | None


def _dedupe(ranked: Sequence[RankedId]) -> list[RankedId]:
    seen: set[str] = set()
    output: list[RankedId] = []
    for item in ranked:
        if item.chunk_id not in seen:
            seen.add(item.chunk_id)
            output.append(item)
    return output


def reciprocal_rank_fusion(
    dense: Sequence[RankedId],
    lexical: Sequence[RankedId],
    *,
    k: int = 60,
) -> list[FusedCandidate]:
    if k < 1:
        raise ValueError("RRF k must be >= 1")
    dense_items = _dedupe(dense)
    lexical_items = _dedupe(lexical)
    dense_rank = {item.chunk_id: index + 1 for index, item in enumerate(dense_items)}
    lexical_rank = {item.chunk_id: index + 1 for index, item in enumerate(lexical_items)}
    dense_score = {item.chunk_id: item.score for item in dense_items}
    lexical_score = {item.chunk_id: item.score for item in lexical_items}
    scores: dict[str, float] = {}
    for chunk_id, rank in dense_rank.items():
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    for chunk_id, rank in lexical_rank.items():
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [
        FusedCandidate(
            chunk_id=chunk_id,
            rank=index + 1,
            score=score,
            dense_rank=dense_rank.get(chunk_id),
            dense_score=dense_score.get(chunk_id),
            lexical_rank=lexical_rank.get(chunk_id),
            lexical_score=lexical_score.get(chunk_id),
        )
        for index, (chunk_id, score) in enumerate(ordered)
    ]


def _normalize(items: Sequence[RankedId]) -> dict[str, float]:
    if not items:
        return {}
    values = [item.score for item in items]
    low, high = min(values), max(values)
    if high - low < 1e-12:
        return {item.chunk_id: 1.0 for item in items}
    return {item.chunk_id: (item.score - low) / (high - low) for item in items}


def weighted_score_fusion(
    dense: Sequence[RankedId],
    lexical: Sequence[RankedId],
    *,
    dense_weight: float = 0.5,
) -> list[FusedCandidate]:
    if not 0.0 <= dense_weight <= 1.0:
        raise ValueError("dense_weight must be in [0, 1]")
    dense_items = _dedupe(dense)
    lexical_items = _dedupe(lexical)
    dense_rank = {item.chunk_id: index + 1 for index, item in enumerate(dense_items)}
    lexical_rank = {item.chunk_id: index + 1 for index, item in enumerate(lexical_items)}
    dense_score = {item.chunk_id: item.score for item in dense_items}
    lexical_score = {item.chunk_id: item.score for item in lexical_items}
    dense_norm = _normalize(dense_items)
    lexical_norm = _normalize(lexical_items)
    scores = {
        chunk_id: dense_weight * dense_norm.get(chunk_id, 0.0)
        + (1.0 - dense_weight) * lexical_norm.get(chunk_id, 0.0)
        for chunk_id in set(dense_norm) | set(lexical_norm)
    }
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [
        FusedCandidate(
            chunk_id=chunk_id,
            rank=index + 1,
            score=score,
            dense_rank=dense_rank.get(chunk_id),
            dense_score=dense_score.get(chunk_id),
            lexical_rank=lexical_rank.get(chunk_id),
            lexical_score=lexical_score.get(chunk_id),
        )
        for index, (chunk_id, score) in enumerate(ordered)
    ]
