"""Two chunking strategies with stable IDs and exact source offsets (ADR-003).

`fixed`: sliding token windows (default 400 tokens, 15% overlap).
`semantic`: heading/paragraph structure, merging small sections and splitting oversized ones.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Literal

from citerag.settings import Settings
from citerag.tokens import count_tokens, token_index

Strategy = Literal["fixed", "semantic"]

_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$", re.MULTILINE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class ChunkDraft:
    chunk_id: str
    ordinal: int
    text: str
    token_count: int
    char_start: int
    char_end: int
    section_path: str
    strategy: Strategy


def make_chunk_id(doc_id: str, index_name: str, strategy: str, ordinal: int, text: str) -> str:
    payload = f"{doc_id}\x1f{index_name}\x1f{strategy}\x1f{ordinal}\x1f{text}".encode()
    return hashlib.sha256(payload).hexdigest()[:32]


def heading_path_at(text: str, offset: int) -> str:
    """Nearest preceding heading path, used to label fixed chunks too."""
    stack: list[tuple[int, str]] = []
    for match in _HEADING.finditer(text):
        if match.start() > offset:
            break
        level = len(match.group(1))
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, match.group(2).strip()))
    return " > ".join(title for _, title in stack)


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _finalize(
    text: str,
    start: int,
    end: int,
    section_path: str,
    strategy: Strategy,
    ordinal: int,
    doc_id: str,
    index_name: str,
) -> ChunkDraft | None:
    start, end = _trim(text, start, end)
    if start >= end:
        return None
    chunk_text = text[start:end]
    return ChunkDraft(
        chunk_id=make_chunk_id(doc_id, index_name, strategy, ordinal, chunk_text),
        ordinal=ordinal,
        text=chunk_text,
        token_count=count_tokens(chunk_text),
        char_start=start,
        char_end=end,
        section_path=section_path,
        strategy=strategy,
    )


def chunk_fixed(
    text: str,
    *,
    doc_id: str,
    index_name: str,
    size: int,
    overlap_pct: float,
    section_path: str = "",
) -> list[ChunkDraft]:
    if not text.strip():
        return []
    index = token_index(text)
    if index.token_count <= size:
        chunk = _finalize(
            text,
            0,
            len(text),
            section_path or heading_path_at(text, 0),
            "fixed",
            0,
            doc_id,
            index_name,
        )
        return [chunk] if chunk else []

    step = max(1, size - round(size * overlap_pct))
    drafts: list[ChunkDraft] = []
    start = 0
    while start < index.token_count:
        end = min(start + size, index.token_count)
        safe_start = index.safe_forward(start)
        safe_end = index.safe_backward(end)
        if safe_start < safe_end:
            chunk_start = index.char_offsets[safe_start]
            chunk = _finalize(
                text,
                chunk_start,
                index.char_offsets[safe_end],
                section_path or heading_path_at(text, chunk_start),
                "fixed",
                len(drafts),
                doc_id,
                index_name,
            )
            if chunk:
                drafts.append(chunk)
        if end >= index.token_count:
            break
        start = max(start + step, start + 1)
    return drafts


@dataclass(frozen=True)
class _Unit:
    text: str
    start: int
    end: int
    level: int | None
    title: str | None
    section_path: str


def _parse_units(text: str) -> list[_Unit]:
    units: list[_Unit] = []
    heading_stack: list[tuple[int, str]] = []
    path = ""

    def current_path() -> str:
        return " > ".join(title for _, title in heading_stack)

    lines = text.splitlines(keepends=True)
    positions: list[tuple[int, int]] = []
    pos = 0
    for line in lines:
        positions.append((pos, pos + len(line)))
        pos += len(line)

    para_start: int | None = None
    para_end: int | None = None

    def flush_paragraph() -> None:
        nonlocal para_start, para_end
        if para_start is not None and para_end is not None:
            segment = text[para_start:para_end]
            if segment.strip():
                units.append(_Unit(segment, para_start, para_end, None, None, current_path()))
        para_start = None
        para_end = None

    i = 0
    while i < len(lines):
        line = lines[i]
        start, end = positions[i]
        stripped = line.strip()
        heading = _HEADING.match(line.rstrip("\r\n"))
        if not stripped:
            flush_paragraph()
            i += 1
            continue
        if heading:
            flush_paragraph()
            level = len(heading.group(1))
            title = heading.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            path = current_path()
            units.append(_Unit(text[start:end], start, end, level, title, path))
            i += 1
            continue
        if stripped.startswith(("```", "~~~")):
            flush_paragraph()
            fence = stripped[:3]
            block_start = start
            block_end = end
            i += 1
            while i < len(lines):
                block_end = positions[i][1]
                if lines[i].strip().startswith(fence):
                    i += 1
                    break
                i += 1
            units.append(
                _Unit(text[block_start:block_end], block_start, block_end, None, None, path)
            )
            continue
        if para_start is None:
            para_start = start
        para_end = end
        i += 1
    flush_paragraph()
    return units


def _split_oversized(
    full_text: str,
    unit: _Unit,
    *,
    doc_id: str,
    index_name: str,
    max_tokens: int,
) -> list[ChunkDraft]:
    relative = unit.text
    spans: list[tuple[int, int]] = []
    cursor = 0
    for match in _SENTENCE_END.finditer(relative):
        spans.append((cursor, match.end()))
        cursor = match.end()
    if cursor < len(relative):
        spans.append((cursor, len(relative)))
    if not spans:
        spans = [(0, len(relative))]

    drafts: list[ChunkDraft] = []
    group_start: int | None = None
    group_end: int | None = None
    group_tokens = 0
    for s, e in spans:
        sentence = relative[s:e]
        tokens = count_tokens(sentence)
        if tokens > max_tokens:
            if group_start is not None and group_end is not None:
                chunk = _finalize(
                    full_text,
                    unit.start + group_start,
                    unit.start + group_end,
                    unit.section_path,
                    "semantic",
                    len(drafts),
                    doc_id,
                    index_name,
                )
                if chunk:
                    drafts.append(chunk)
                group_start = group_end = None
                group_tokens = 0
            for piece in chunk_fixed(
                sentence,
                doc_id=doc_id,
                index_name=index_name,
                size=max_tokens,
                overlap_pct=0.0,
                section_path=unit.section_path,
            ):
                chunk = _finalize(
                    full_text,
                    unit.start + s + piece.char_start,
                    unit.start + s + piece.char_end,
                    unit.section_path,
                    "semantic",
                    len(drafts),
                    doc_id,
                    index_name,
                )
                if chunk:
                    drafts.append(chunk)
            continue
        if group_start is not None and group_tokens + tokens > max_tokens:
            chunk = _finalize(
                full_text,
                unit.start + group_start,
                unit.start + (group_end or group_start),
                unit.section_path,
                "semantic",
                len(drafts),
                doc_id,
                index_name,
            )
            if chunk:
                drafts.append(chunk)
            group_start = group_end = None
            group_tokens = 0
        if group_start is None:
            group_start = s
        group_end = e
        group_tokens += tokens
    if group_start is not None and group_end is not None:
        chunk = _finalize(
            full_text,
            unit.start + group_start,
            unit.start + group_end,
            unit.section_path,
            "semantic",
            len(drafts),
            doc_id,
            index_name,
        )
        if chunk:
            drafts.append(chunk)
    return drafts


def chunk_semantic(
    text: str,
    *,
    doc_id: str,
    index_name: str,
    min_tokens: int,
    max_tokens: int,
) -> list[ChunkDraft]:
    if not text.strip():
        return []
    units = _parse_units(text)
    raw: list[ChunkDraft] = []
    current_start: int | None = None
    current_end: int | None = None
    current_path = ""
    current_tokens = 0

    def flush() -> None:
        nonlocal current_start, current_end, current_path, current_tokens
        if current_start is not None and current_end is not None:
            chunk = _finalize(
                text,
                current_start,
                current_end,
                current_path,
                "semantic",
                len(raw),
                doc_id,
                index_name,
            )
            if chunk:
                raw.append(chunk)
        current_start = current_end = None
        current_tokens = 0

    for unit in units:
        tokens = count_tokens(unit.text)
        if unit.level is not None:
            flush()
            current_path = unit.section_path
        if tokens > max_tokens:
            flush()
            for chunk in _split_oversized(
                text, unit, doc_id=doc_id, index_name=index_name, max_tokens=max_tokens
            ):
                raw.append(
                    ChunkDraft(
                        chunk_id=make_chunk_id(
                            doc_id, index_name, "semantic", len(raw), chunk.text
                        ),
                        ordinal=len(raw),
                        text=chunk.text,
                        token_count=chunk.token_count,
                        char_start=chunk.char_start,
                        char_end=chunk.char_end,
                        section_path=chunk.section_path,
                        strategy="semantic",
                    )
                )
            continue
        if current_start is None:
            current_start = unit.start
            current_end = unit.end
            current_path = unit.section_path
            current_tokens = tokens
            continue
        if current_path != unit.section_path or current_tokens + tokens > max_tokens:
            flush()
            current_start = unit.start
            current_end = unit.end
            current_path = unit.section_path
            current_tokens = tokens
        else:
            current_end = unit.end
            current_tokens += tokens
    flush()

    # Merge undersized chunks into the following section they introduce (never across siblings).
    merged: list[ChunkDraft] = []
    for chunk in raw:
        if (
            merged
            and merged[-1].token_count < min_tokens
            and chunk.section_path.startswith(merged[-1].section_path)
            and merged[-1].token_count + chunk.token_count <= max_tokens
        ):
            previous = merged.pop()
            start = min(previous.char_start, chunk.char_start)
            end = max(previous.char_end, chunk.char_end)
            combined = text[start:end]
            merged.append(
                ChunkDraft(
                    chunk_id=make_chunk_id(doc_id, index_name, "semantic", len(merged), combined),
                    ordinal=len(merged),
                    text=combined,
                    token_count=count_tokens(combined),
                    char_start=start,
                    char_end=end,
                    section_path=previous.section_path,
                    strategy="semantic",
                )
            )
        else:
            merged.append(chunk)
    return [
        ChunkDraft(
            chunk_id=make_chunk_id(doc_id, index_name, "semantic", ordinal, chunk.text),
            ordinal=ordinal,
            text=chunk.text,
            token_count=chunk.token_count,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
            section_path=chunk.section_path,
            strategy="semantic",
        )
        for ordinal, chunk in enumerate(merged)
    ]


def chunk_document(
    text: str,
    *,
    doc_id: str,
    index_name: str,
    strategy: Strategy,
    settings: Settings,
) -> list[ChunkDraft]:
    if strategy == "fixed":
        return chunk_fixed(
            text,
            doc_id=doc_id,
            index_name=index_name,
            size=settings.chunk_size_tokens,
            overlap_pct=settings.chunk_overlap_pct,
        )
    if strategy == "semantic":
        return chunk_semantic(
            text,
            doc_id=doc_id,
            index_name=index_name,
            min_tokens=settings.semantic_min_tokens,
            max_tokens=settings.semantic_max_tokens,
        )
    raise ValueError(f"unknown chunk strategy: {strategy}")
