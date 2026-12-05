"""Chunking-agnostic retrieval metrics (doc + character-span gold)."""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from statistics import mean
from typing import Literal

Split = Literal["dev", "held_out"]


@dataclass(frozen=True)
class GoldSpan:
    doc_id: str
    char_start: int
    char_end: int


@dataclass(frozen=True)
class RetrievedSpan:
    chunk_id: str
    doc_id: str
    char_start: int
    char_end: int
    rank: int


def span_overlap(gold: GoldSpan, retrieved: RetrievedSpan) -> float:
    if gold.doc_id != retrieved.doc_id:
        return 0.0
    overlap = max(
        0, min(gold.char_end, retrieved.char_end) - max(gold.char_start, retrieved.char_start)
    )
    length = max(1, gold.char_end - gold.char_start)
    return overlap / length


def is_hit(gold: GoldSpan, retrieved: RetrievedSpan, threshold: float = 0.5) -> bool:
    return span_overlap(gold, retrieved) >= threshold


def hit_spans(
    gold_spans: Sequence[GoldSpan],
    retrieved: Sequence[RetrievedSpan],
    *,
    k: int,
    threshold: float = 0.5,
) -> set[int]:
    hits: set[int] = set()
    for item in retrieved:
        if item.rank > k:
            continue
        for index, gold in enumerate(gold_spans):
            if is_hit(gold, item, threshold):
                hits.add(index)
    return hits


def recall_at_k(
    gold_spans: Sequence[GoldSpan],
    retrieved: Sequence[RetrievedSpan],
    k: int,
    *,
    threshold: float = 0.5,
) -> float:
    """Question-level hit rate: 1 if any gold span is hit in the top k."""
    if not gold_spans:
        return 0.0
    return 1.0 if hit_spans(gold_spans, retrieved, k=k, threshold=threshold) else 0.0


def evidence_recall_at_k(
    gold_spans: Sequence[GoldSpan],
    retrieved: Sequence[RetrievedSpan],
    k: int,
    *,
    threshold: float = 0.5,
) -> float:
    if not gold_spans:
        return 0.0
    return len(hit_spans(gold_spans, retrieved, k=k, threshold=threshold)) / len(gold_spans)


def mrr(
    gold_spans: Sequence[GoldSpan],
    retrieved: Sequence[RetrievedSpan],
    *,
    threshold: float = 0.5,
) -> float:
    if not gold_spans:
        return 0.0
    for item in sorted(retrieved, key=lambda entry: entry.rank):
        if any(is_hit(gold, item, threshold) for gold in gold_spans):
            return 1.0 / item.rank
    return 0.0


def ndcg_at_k(
    gold_spans: Sequence[GoldSpan],
    retrieved: Sequence[RetrievedSpan],
    k: int = 10,
    *,
    threshold: float = 0.5,
) -> float:
    if not gold_spans or k <= 0:
        return 0.0
    matched: set[int] = set()
    dcg = 0.0
    for item in sorted(retrieved, key=lambda entry: entry.rank):
        if item.rank > k:
            continue
        for index, gold in enumerate(gold_spans):
            if index not in matched and is_hit(gold, item, threshold):
                matched.add(index)
                dcg += 1.0 / math.log2(item.rank + 1)
                break
    ideal = min(len(gold_spans), k)
    idcg = sum(1.0 / math.log2(position + 1) for position in range(1, ideal + 1))
    return dcg / idcg if idcg else 0.0


def bootstrap_ci(
    values: Sequence[float],
    *,
    samples: int = 1000,
    seed: int = 42,
    confidence: float = 0.95,
) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    rng = random.Random(seed)
    means = [mean(rng.choices(values, k=len(values))) for _ in range(samples)]
    means.sort()
    alpha = (1.0 - confidence) / 2.0
    low = means[int(alpha * (len(means) - 1))]
    high = means[int((1.0 - alpha) * (len(means) - 1))]
    return low, high


def aggregate_metrics(per_question: Iterable[dict[str, float]]) -> dict[str, float]:
    rows = list(per_question)
    if not rows:
        return {}
    keys = sorted(rows[0])
    return {key: mean(row[key] for row in rows) for key in keys}
