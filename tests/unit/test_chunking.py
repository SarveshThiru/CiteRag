from __future__ import annotations

from itertools import pairwise

import pytest

from citerag.chunking import (
    chunk_document,
    chunk_fixed,
    chunk_semantic,
    heading_path_at,
)
from citerag.settings import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(auth_required=False, embedding_provider="fake", reranker_provider="identity")


def test_empty_document_produces_no_chunks(settings: Settings) -> None:
    assert chunk_document("", doc_id="d", index_name="i", strategy="fixed", settings=settings) == []
    assert (
        chunk_document("   \n\n ", doc_id="d", index_name="i", strategy="fixed", settings=settings)
        == []
    )
    assert (
        chunk_document("", doc_id="d", index_name="i", strategy="semantic", settings=settings) == []
    )


def test_short_document_is_one_exact_chunk(settings: Settings) -> None:
    text = "A short paragraph about PostgreSQL."
    chunks = chunk_fixed(text, doc_id="d", index_name="fixed", size=400, overlap_pct=0.15)
    assert len(chunks) == 1
    assert chunks[0].text == text
    assert chunks[0].char_start == 0
    assert chunks[0].char_end == len(text)
    assert chunks[0].ordinal == 0
    assert chunks[0].strategy == "fixed"


def test_fixed_window_offsets_overlap_and_determinism(settings: Settings) -> None:
    text = " ".join(f"word{i}" for i in range(1200))
    first = chunk_fixed(text, doc_id="d", index_name="fixed", size=400, overlap_pct=0.15)
    second = chunk_fixed(text, doc_id="d", index_name="fixed", size=400, overlap_pct=0.15)
    assert first == second
    assert len(first) > 2
    assert first[0].char_start == 0
    assert first[-1].char_end == len(text)
    for index, chunk in enumerate(first):
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.token_count <= 400
        assert chunk.text.strip()
        assert chunk.ordinal == index
    assert first[1].char_start < first[0].char_end


def test_fixed_chunks_are_labeled_with_section_paths() -> None:
    text = "# Alpha\n\n" + "alpha sentence. " * 300 + "\n\n## Beta\n\n" + "beta sentence. " * 300
    chunks = chunk_fixed(text, doc_id="d", index_name="fixed", size=100, overlap_pct=0.0)
    assert chunks[0].section_path == "Alpha"
    assert any(chunk.section_path == "Alpha > Beta" for chunk in chunks)
    assert all(chunk.section_path == heading_path_at(text, chunk.char_start) for chunk in chunks)


def test_fixed_unicode_offsets_are_exact() -> None:
    text = ("café 😀 🚀 naïve — “quotes”\n" * 200).strip()
    chunks = chunk_fixed(text, doc_id="d", index_name="fixed", size=32, overlap_pct=0.2)
    assert len(chunks) > 1
    for chunk in chunks:
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.text


def test_fixed_zero_overlap_has_no_shared_character_ranges() -> None:
    chunks = chunk_fixed(
        " ".join(f"t{i}" for i in range(500)),
        doc_id="d",
        index_name="fixed",
        size=100,
        overlap_pct=0.0,
    )
    for left, right in pairwise(chunks):
        assert left.char_end <= right.char_start


def test_semantic_heading_paths_and_offsets() -> None:
    text = (
        "# Alpha\n\n"
        + "alpha paragraph. " * 40
        + "\n\n## Beta\n\n"
        + "beta paragraph. " * 60
        + "\n\n## Gamma\n\n"
        + "gamma sentence. " * 50
    )
    chunks = chunk_semantic(text, doc_id="d", index_name="semantic", min_tokens=80, max_tokens=200)
    assert chunks
    paths = {chunk.section_path for chunk in chunks}
    assert "Alpha" in paths
    assert any(path.startswith("Alpha > Beta") for path in paths)
    assert any(path.startswith("Alpha > Gamma") for path in paths)
    for chunk in chunks:
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.token_count <= 200
        assert chunk.text.strip()


def test_semantic_merges_small_section_into_child() -> None:
    text = "# Parent\n\nTiny.\n\n## Child\n\n" + "A real section with enough content. " * 40
    chunks = chunk_semantic(text, doc_id="d", index_name="semantic", min_tokens=80, max_tokens=400)
    assert chunks
    assert chunks[0].section_path == "Parent"
    assert "Tiny." in chunks[0].text
    assert "Child" in chunks[0].text


def test_semantic_splits_oversized_paragraph() -> None:
    text = "# Heading\n\n" + "This is one sentence. " * 400
    chunks = chunk_semantic(text, doc_id="d", index_name="semantic", min_tokens=50, max_tokens=150)
    assert len(chunks) > 2
    for chunk in chunks:
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.token_count <= 150


def test_semantic_very_long_unpunctuated_paragraph() -> None:
    text = "# H\n\n" + "x" * 5000
    chunks = chunk_semantic(text, doc_id="d", index_name="semantic", min_tokens=50, max_tokens=120)
    assert chunks
    for chunk in chunks:
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.token_count <= 120


def test_semantic_flushes_group_before_oversized_sentence() -> None:
    text = "# H\n\nA normal sentence. " + "y" * 5000
    chunks = chunk_semantic(text, doc_id="d", index_name="semantic", min_tokens=50, max_tokens=120)
    assert len(chunks) >= 2
    assert "A normal sentence." in chunks[0].text
    for chunk in chunks:
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.token_count <= 120


def test_semantic_preserves_fenced_code_blocks() -> None:
    text = "# H\n\nBefore.\n\n```sql\nSELECT 1;\nSELECT 2;\n```\n\nAfter.\n"
    chunks = chunk_semantic(text, doc_id="d", index_name="semantic", min_tokens=10, max_tokens=200)
    joined = "".join(chunk.text for chunk in chunks)
    assert "SELECT 1;" in joined
    assert "```sql" in joined
    assert chunks[-1].text.rstrip().endswith("After.")


def test_semantic_flushes_when_paragraph_budget_is_exceeded() -> None:
    paragraphs = "\n\n".join("This paragraph has several words in it. " * 8 for _ in range(8))
    chunks = chunk_semantic(
        paragraphs, doc_id="d", index_name="semantic", min_tokens=20, max_tokens=80
    )
    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.token_count <= 80
        assert paragraphs[chunk.char_start : chunk.char_end] == chunk.text


def test_semantic_no_headings_still_chunks() -> None:
    text = " ".join(f"paragraph{i}." for i in range(300))
    chunks = chunk_semantic(text, doc_id="d", index_name="semantic", min_tokens=50, max_tokens=100)
    assert len(chunks) > 1
    assert all(chunk.section_path == "" for chunk in chunks)


def test_chunk_ids_stable_and_index_specific() -> None:
    text = "Some repeatable text about a database."
    fixed_a = chunk_document(
        text, doc_id="d", index_name="a", strategy="fixed", settings=Settings(auth_required=False)
    )
    fixed_b = chunk_document(
        text, doc_id="d", index_name="a", strategy="fixed", settings=Settings(auth_required=False)
    )
    fixed_c = chunk_document(
        text, doc_id="d", index_name="c", strategy="fixed", settings=Settings(auth_required=False)
    )
    assert fixed_a[0].chunk_id == fixed_b[0].chunk_id
    assert fixed_a[0].chunk_id != fixed_c[0].chunk_id


def test_unknown_strategy_rejected(settings: Settings) -> None:
    with pytest.raises(ValueError):
        chunk_document("text", doc_id="d", index_name="i", strategy="bogus", settings=settings)  # type: ignore[arg-type]
