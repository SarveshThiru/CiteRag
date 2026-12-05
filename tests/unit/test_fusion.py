from __future__ import annotations

import pytest

from citerag.fusion import reciprocal_rank_fusion, weighted_score_fusion
from citerag.lexical import RankedId


def test_rrf_hand_computed() -> None:
    fused = reciprocal_rank_fusion(
        [RankedId("a", 0.9), RankedId("b", 0.8)],
        [RankedId("b", 12.0), RankedId("c", 11.0)],
        k=60,
    )
    assert [item.chunk_id for item in fused] == ["b", "a", "c"]
    assert fused[0].score == pytest.approx(1 / 62 + 1 / 61)
    assert fused[1].score == pytest.approx(1 / 61)
    assert fused[2].score == pytest.approx(1 / 62)
    assert fused[0].dense_rank == 2
    assert fused[0].lexical_rank == 1
    assert fused[1].lexical_rank is None
    assert fused[1].lexical_score is None
    assert fused[2].dense_rank is None


def test_rrf_tie_break_is_chunk_id() -> None:
    fused = reciprocal_rank_fusion([RankedId("b", 1)], [RankedId("a", 1)], k=60)
    assert [item.chunk_id for item in fused] == ["a", "b"]
    assert fused[0].score == fused[1].score


def test_rrf_dedupes_duplicate_ids() -> None:
    fused = reciprocal_rank_fusion([RankedId("a", 1), RankedId("a", 2)], [RankedId("a", 3)], k=60)
    assert len(fused) == 1
    assert fused[0].score == pytest.approx(2 / 61)
    assert fused[0].dense_rank == 1
    assert fused[0].lexical_rank == 1


def test_rrf_empty_lists() -> None:
    assert reciprocal_rank_fusion([], []) == []
    only_dense = reciprocal_rank_fusion([RankedId("a", 1)], [], k=10)
    assert only_dense[0].chunk_id == "a"
    assert only_dense[0].score == pytest.approx(1 / 11)


def test_rrf_invalid_k() -> None:
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], [], k=0)


def test_weighted_hand_computed() -> None:
    fused = weighted_score_fusion(
        [RankedId("a", 0.9), RankedId("b", 0.1)],
        [RankedId("b", 20.0), RankedId("c", 0.0)],
        dense_weight=0.5,
    )
    scores = {item.chunk_id: item.score for item in fused}
    assert scores["a"] == pytest.approx(0.5)
    assert scores["b"] == pytest.approx(0.5)
    assert scores["c"] == pytest.approx(0.0)
    assert [item.chunk_id for item in fused] == ["a", "b", "c"]


def test_weighted_equal_scores_normalize_to_one() -> None:
    fused = weighted_score_fusion([RankedId("a", 5), RankedId("b", 5)], [], dense_weight=1.0)
    assert all(item.score == pytest.approx(1.0) for item in fused)
    assert [item.chunk_id for item in fused] == ["a", "b"]


def test_weighted_missing_from_one_list() -> None:
    fused = weighted_score_fusion([RankedId("a", 1)], [RankedId("b", 2)], dense_weight=0.25)
    scores = {item.chunk_id: item.score for item in fused}
    assert scores["a"] == pytest.approx(0.25)
    assert scores["b"] == pytest.approx(0.75)
    assert [item.chunk_id for item in fused] == ["b", "a"]


def test_weighted_invalid_weight() -> None:
    with pytest.raises(ValueError):
        weighted_score_fusion([], [], dense_weight=1.5)
