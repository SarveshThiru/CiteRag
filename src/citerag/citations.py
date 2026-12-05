"""Deterministic citation parsing, enforcement, sentence coverage, and quote spans."""

from __future__ import annotations

import re
from dataclasses import dataclass

from citerag.generation import ABSTENTION_SENTENCE
from citerag.repository import ChunkRecord

_MARKER = re.compile(r"\[c\s*:[^\]]*\]")
_VALID = re.compile(r"\[c:([A-Za-z0-9_-]+)\]")
_WORDS = re.compile(r"[A-Za-z0-9_]+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_ABSTENTION = "can't find this in the provided documents"


@dataclass(frozen=True)
class EnforcementResult:
    text: str
    valid_ids: list[str]
    invalid_ids: list[str]
    total_markers: int
    valid_markers: int
    uncited_sentence_count: int
    abstained: bool
    validity_rate: float


@dataclass(frozen=True)
class CitationSpan:
    chunk_id: str
    doc_id: str
    doc_title: str
    source_url: str | None
    section_path: str
    char_start: int
    char_end: int
    quote: str


def is_abstention(text: str) -> bool:
    normalized = text.casefold().replace("\u2019", "'")
    return _ABSTENTION in normalized or "cannot find this in the provided documents" in normalized


def split_sentences(text: str) -> list[str]:
    return [
        sentence.strip() for sentence in _SENTENCE_SPLIT.split(text.strip()) if sentence.strip()
    ]


def count_uncited_sentences(text: str) -> int:
    count = 0
    for sentence in split_sentences(text):
        if not any(character.isalnum() for character in sentence):
            continue
        if is_abstention(sentence):
            continue
        if not _VALID.search(sentence):
            count += 1
    return count


def enforce_citations(answer: str, allowed_ids: set[str]) -> EnforcementResult:
    invalid_ids: list[str] = []
    total_markers = 0
    valid_markers = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal total_markers, valid_markers
        total_markers += 1
        exact = _VALID.fullmatch(match.group(0))
        if exact and exact.group(1) in allowed_ids:
            valid_markers += 1
            return f"[c:{exact.group(1)}]"
        invalid_ids.append(match.group(0))
        return ""

    cleaned = _MARKER.sub(replace, answer)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    valid_ids: list[str] = []
    for match in _VALID.finditer(cleaned):
        if match.group(1) not in valid_ids:
            valid_ids.append(match.group(1))
    abstained = is_abstention(cleaned)
    uncited = 0 if abstained else count_uncited_sentences(cleaned)
    validity = valid_markers / total_markers if total_markers else 1.0
    if abstained:
        valid_ids = []
    return EnforcementResult(
        text=cleaned,
        valid_ids=valid_ids,
        invalid_ids=invalid_ids,
        total_markers=total_markers,
        valid_markers=valid_markers,
        uncited_sentence_count=uncited,
        abstained=abstained,
        validity_rate=validity,
    )


def _word_overlap(left: str, right: str) -> float:
    left_words = {word.lower() for word in _WORDS.findall(left)}
    right_words = {word.lower() for word in _WORDS.findall(right)}
    if not left_words:
        return 0.0
    return len(left_words & right_words) / len(left_words)


def best_quote_span(record: ChunkRecord, answer_text: str) -> CitationSpan:
    citation_sentence = ""
    for sentence in split_sentences(answer_text):
        if f"[c:{record.chunk_id}]" in sentence:
            citation_sentence = sentence
            break
    candidates = split_sentences(record.text) or [record.text]
    best = max(candidates, key=lambda candidate: _word_overlap(citation_sentence, candidate))
    if _word_overlap(citation_sentence, best) < 0.15:
        best = candidates[0]
    best = best[:400]
    index = record.text.find(best)
    if index < 0:
        best = record.text[:400]
        index = 0
    return CitationSpan(
        chunk_id=record.chunk_id,
        doc_id=record.doc_id,
        doc_title=record.doc_title,
        source_url=record.source_url,
        section_path=record.section_path,
        char_start=record.char_start + index,
        char_end=record.char_start + index + len(best),
        quote=best,
    )


def build_citation_spans(
    valid_ids: list[str], records: dict[str, ChunkRecord], answer_text: str
) -> list[CitationSpan]:
    spans: list[CitationSpan] = []
    for chunk_id in valid_ids:
        record = records.get(chunk_id)
        if record is not None:
            spans.append(best_quote_span(record, answer_text))
    return spans


__all__ = [
    "ABSTENTION_SENTENCE",
    "CitationSpan",
    "EnforcementResult",
    "best_quote_span",
    "build_citation_spans",
    "count_uncited_sentences",
    "enforce_citations",
    "is_abstention",
    "split_sentences",
]
