from __future__ import annotations

from citerag.citations import (
    best_quote_span,
    build_citation_spans,
    count_uncited_sentences,
    enforce_citations,
    is_abstention,
    split_sentences,
)
from citerag.repository import ChunkRecord


def record(text: str, start: int = 100) -> ChunkRecord:
    return ChunkRecord(
        chunk_id="abc123",
        doc_id="doc1",
        doc_title="Doc One",
        source_url="https://example.test/doc",
        section_path="Chapter > Section",
        text=text,
        char_start=start,
        char_end=start + len(text),
    )


def test_valid_citations_are_kept_canonically() -> None:
    result = enforce_citations("Fact one [c:abc123]. Fact two [c:abc123].", {"abc123"})
    assert result.valid_ids == ["abc123"]
    assert result.valid_markers == 2
    assert result.total_markers == 2
    assert result.invalid_ids == []
    assert result.validity_rate == 1.0
    assert result.uncited_sentence_count == 0
    assert "[c:abc123]" in result.text


def test_unknown_citation_is_stripped_and_flagged() -> None:
    result = enforce_citations("Fact one [c:abc123]. Fact two [c:deadbeef].", {"abc123"})
    assert result.valid_ids == ["abc123"]
    assert result.invalid_ids == ["[c:deadbeef]"]
    assert "deadbeef" not in result.text
    assert result.uncited_sentence_count == 1
    assert result.validity_rate == 0.5


def test_malformed_and_spaced_markers_are_stripped() -> None:
    result = enforce_citations("A [c:]. B [c: abc123]. C [c:abc123!].", {"abc123"})
    assert result.valid_ids == []
    assert result.total_markers == 3
    assert result.validity_rate == 0.0
    assert result.uncited_sentence_count == 3


def test_mixed_valid_invalid_and_duplicates() -> None:
    result = enforce_citations(
        "One [c:abc123]. Two [c:deadbeef] [c:abc123] [c:abc123].", {"abc123"}
    )
    assert result.valid_ids == ["abc123"]
    assert result.invalid_ids == ["[c:deadbeef]"]
    assert result.valid_markers == 3
    assert result.total_markers == 4
    assert result.validity_rate == 0.75


def test_abstention_clears_citations_and_uncited_count() -> None:
    result = enforce_citations(
        "I can\u2019t find this in the provided documents. [c:deadbeef]",
        {"abc123"},
    )
    assert result.abstained is True
    assert result.valid_ids == []
    assert result.uncited_sentence_count == 0
    assert is_abstention("I cannot find this in the provided documents.")


def test_no_citations_validity_is_one() -> None:
    result = enforce_citations("An uncited answer.", {"abc123"})
    assert result.validity_rate == 1.0
    assert result.uncited_sentence_count == 1


def test_uncited_sentence_counting() -> None:
    text = "Cited sentence [c:abc123]. Uncited sentence. Another cited one [c:abc123]."
    assert count_uncited_sentences(text) == 1
    assert split_sentences("One. Two! Three?\nFour") == ["One.", "Two!", "Three?", "Four"]


def test_quote_span_maps_back_to_record_text() -> None:
    text = "Alpha beta gamma are relevant. Delta epsilon zeta are not."
    rec = record(text)
    span = best_quote_span(rec, "Alpha beta is discussed here [c:abc123].")
    assert span.quote == "Alpha beta gamma are relevant."
    assert span.char_start == 100
    assert span.char_end == 100 + len(span.quote)
    assert rec.text[span.char_start - rec.char_start : span.char_end - rec.char_start] == span.quote


def test_quote_span_falls_back_when_no_overlap() -> None:
    rec = record("First sentence. Second sentence.")
    span = best_quote_span(rec, "Completely unrelated words [c:abc123].")
    assert span.quote == "First sentence."
    assert rec.text[span.char_start - rec.char_start : span.char_end - rec.char_start] == span.quote


def test_build_citation_spans_skips_unknown_records() -> None:
    rec = record("Supported text here.")
    spans = build_citation_spans(
        ["abc123", "missing"], {"abc123": rec}, "Supported text [c:abc123]."
    )
    assert [span.chunk_id for span in spans] == ["abc123"]
