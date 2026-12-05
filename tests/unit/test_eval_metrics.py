from __future__ import annotations

import math

import pytest

from citerag.eval_metrics import (
    GoldSpan,
    RetrievedSpan,
    bootstrap_ci,
    evidence_recall_at_k,
    hit_spans,
    is_hit,
    mrr,
    ndcg_at_k,
    recall_at_k,
    span_overlap,
)


def span() -> GoldSpan:
    return GoldSpan(doc_id="d1", char_start=100, char_end=200)


def retrieved(rank: int, start: int = 100, end: int = 200, doc: str = "d1") -> RetrievedSpan:
    return RetrievedSpan(chunk_id=f"c{rank}", doc_id=doc, char_start=start, char_end=end, rank=rank)


def test_span_overlap_and_threshold() -> None:
    assert span_overlap(span(), retrieved(1, 100, 200)) == 1.0
    assert span_overlap(span(), retrieved(1, 150, 250)) == 0.5
    assert is_hit(span(), retrieved(1, 150, 250)) is True
    assert is_hit(span(), retrieved(1, 151, 250)) is False
    assert span_overlap(span(), retrieved(1, doc="d2")) == 0.0


def test_recall_mrr_ndcg_hand_computed() -> None:
    gold = [span()]
    results = [retrieved(1, 0, 50), retrieved(2, 100, 200)]
    assert recall_at_k(gold, results, 1) == 0.0
    assert recall_at_k(gold, results, 2) == 1.0
    assert mrr(gold, results) == pytest.approx(0.5)
    assert ndcg_at_k(gold, results, 10) == pytest.approx(1 / math.log2(3))


def test_duplicate_hits_do_not_double_count_ndcg_or_evidence_recall() -> None:
    gold = [span(), GoldSpan("d1", 300, 400)]
    results = [
        retrieved(1, 100, 200),
        retrieved(2, 100, 200),
        retrieved(3, 300, 400),
    ]
    assert hit_spans(gold, results, k=10) == {0, 1}
    assert evidence_recall_at_k(gold, results, 10) == 1.0
    expected = 1.0 + 1 / math.log2(4)
    ideal = 1.0 + 1 / math.log2(3)
    assert ndcg_at_k(gold, results, 10) == pytest.approx(expected / ideal)


def test_duplicate_hits_can_inflate_recall_only_at_question_level() -> None:
    gold = [span(), GoldSpan("d1", 300, 400)]
    results = [retrieved(1, 100, 200), retrieved(2, 100, 200)]
    assert evidence_recall_at_k(gold, results, 10) == 0.5
    assert recall_at_k(gold, results, 10) == 1.0


def test_no_gold_and_no_results() -> None:
    assert recall_at_k([], [retrieved(1)], 5) == 0.0
    assert mrr([], [retrieved(1)]) == 0.0
    assert ndcg_at_k([], [retrieved(1)], 10) == 0.0
    assert evidence_recall_at_k([span()], [], 5) == 0.0
    assert mrr([span()], []) == 0.0


def test_k_cutoff() -> None:
    gold = [span()]
    results = [retrieved(1, 0, 50), retrieved(2, 0, 50), retrieved(6, 100, 200)]
    assert recall_at_k(gold, results, 5) == 0.0
    assert recall_at_k(gold, results, 10) == 1.0
    assert mrr(gold, results) == pytest.approx(1 / 6)


def test_ndcg_ideal_capped_at_k() -> None:
    gold = [GoldSpan("d1", i * 10, i * 10 + 5) for i in range(30)]
    results = [retrieved(i, i * 10, i * 10 + 5) for i in range(1, 11)]
    assert ndcg_at_k(gold, results, 10) == pytest.approx(1.0)


def test_bootstrap_ci_is_deterministic_and_bounded() -> None:
    values = [0.0, 1.0, 1.0, 1.0, 0.0, 1.0]
    low1, high1 = bootstrap_ci(values, samples=200, seed=7)
    low2, high2 = bootstrap_ci(values, samples=200, seed=7)
    assert (low1, high1) == (low2, high2)
    assert 0.0 <= low1 <= high1 <= 1.0
    assert bootstrap_ci([], samples=10) == (0.0, 0.0)
