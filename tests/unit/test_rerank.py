"""Cross-encoder reranker behavior with a fake model; no network or model download."""

from __future__ import annotations

import numpy as np
import pytest

from citerag.rerank import CrossEncoderReranker, IdentityReranker, build_reranker
from citerag.settings import Settings


class FakeCrossEncoder:
    def __init__(self, scores: list[float]) -> None:
        self.scores = scores
        self.calls = 0

    def predict(
        self, pairs: list[tuple[str, str]], batch_size: int, show_progress_bar: bool
    ) -> np.ndarray:
        self.calls += 1
        assert batch_size == 4
        assert show_progress_bar is False
        return np.asarray(self.scores[: len(pairs)], dtype=np.float32)


async def test_cross_encoder_reranker_sorts_and_ties_break_by_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reranker = CrossEncoderReranker("fake-cross", max_length=32, batch_size=4)
    assert reranker.ready is False
    model = FakeCrossEncoder([0.2, 0.9, 0.2])

    monkeypatch.setattr(reranker, "_load", lambda: setattr(reranker, "_model", model))
    await reranker.warmup()
    assert reranker.ready is True

    ranked = await reranker.rerank("query", [("b", "text b"), ("a", "text a"), ("c", "text c")])
    assert [(chunk_id, round(score, 2)) for chunk_id, score in ranked] == [
        ("a", 0.9),
        ("b", 0.2),
        ("c", 0.2),
    ]
    assert model.calls == 1

    assert await reranker.rerank("query", []) == []


async def test_predict_requires_loaded_model() -> None:
    with pytest.raises(RuntimeError, match="not loaded"):
        CrossEncoderReranker("missing")._predict_sync("q", [("a", "text")])


async def test_identity_and_builder() -> None:
    identity = IdentityReranker()
    assert identity.ready is True
    await identity.warmup()
    ranked = await identity.rerank("q", [("a", "one"), ("b", "two")])
    assert ranked == [("a", 1.0), ("b", 0.5)]

    settings = Settings(auth_required=False, reranker_provider="identity")
    assert isinstance(build_reranker(settings), IdentityReranker)
    cross = build_reranker(settings.model_copy(update={"reranker_provider": "cross_encoder"}))
    assert isinstance(cross, CrossEncoderReranker)
