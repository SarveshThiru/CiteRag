"""Text extraction for md/txt/html/pdf. Output is section-preserving plain text.

Character offsets in chunks and gold spans always index this extracted text, never the bytes of the
original file. For PDFs, pages become `# Page N` headings so citations can point at a page section.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".md", ".markdown", ".txt", ".html", ".htm", ".pdf"}
MIME_BY_EXTENSION = {
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".txt": "text/plain",
    ".html": "text/html",
    ".htm": "text/html",
    ".pdf": "application/pdf",
}

_HEADINGS = {f"h{i}": i for i in range(1, 7)}
_BLOCK_CONTAINERS = {"div", "section", "article", "blockquote", "dl", "main"}
_IGNORED = {"script", "style", "nav", "header", "footer", "noscript", "form", "svg"}


class ExtractionError(ValueError):
    """Bad or unsupported input. Callers map this to HTTP 400."""


@dataclass(frozen=True)
class ExtractedDocument:
    title: str
    text: str
    mime_type: str
    source_url: str | None
    source_path: str | None
    metadata: dict[str, Any] = field(default_factory=dict)


def sanitize_filename(filename: str) -> str:
    normalized = filename.replace("\\", "/")
    base = PurePosixPath(normalized).name.strip()
    if base in {"", ".", ".."}:
        raise ExtractionError("invalid filename")
    if "\x00" in base:
        raise ExtractionError("filename contains NUL bytes")
    if len(base) > 200:
        raise ExtractionError("filename too long")
    return base


def _squash(value: str) -> str:
    text = " ".join(value.split())
    text = re.sub(r"\s+([,.;:!?%)\]])", r"\1", text)
    text = re.sub(r"([(\[])\s+", r"\1", text)
    return text


def _normalize(text: str) -> str:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    output: list[str] = []
    blank = False
    for line in lines:
        if line.strip():
            output.append(line)
            blank = False
        elif not blank:
            output.append("")
            blank = True
    return "\n".join(output).strip()


def _inline_text(element: Tag) -> str:
    return _squash(element.get_text(" ", strip=True))


def _extract_html(data: bytes) -> tuple[str, str]:
    soup = BeautifulSoup(data, "lxml")
    for tag in soup.find_all(list(_IGNORED)):
        tag.decompose()
    root = soup.find(id="docContent") or soup.find("main") or soup.body or soup
    title_tag = root.find("h1") if isinstance(root, Tag) else None
    title = _squash(title_tag.get_text(" ", strip=True)) if title_tag else ""
    if not title and soup.title and soup.title.string:
        title = _squash(soup.title.string.split(":")[-1])

    out: list[str] = []

    def emit(value: str, surrounding_blank: bool = True) -> None:
        if value.strip():
            out.append(value.rstrip())
            if surrounding_blank:
                out.append("")

    def walk(element: Tag) -> None:
        for child in element.children:
            if isinstance(child, NavigableString):
                text = _squash(str(child))
                if text:
                    emit(text)
                continue
            if not isinstance(child, Tag):
                continue
            name = (child.name or "").lower()
            if name in _IGNORED:
                continue
            if name in _HEADINGS:
                emit(f"{'#' * _HEADINGS[name]} {_inline_text(child)}")
            elif name == "p":
                emit(_inline_text(child))
            elif name == "pre":
                emit(child.get_text("\n", strip=False).strip("\n"))
            elif name == "li":
                emit(f"- {_inline_text(child)}", surrounding_blank=False)
            elif name == "dt":
                emit(_inline_text(child), surrounding_blank=False)
            elif name == "dd":
                emit(f"  {_inline_text(child)}")
            elif name == "table":
                for row in child.find_all("tr"):
                    cells = [
                        _inline_text(cell)
                        for cell in row.find_all(["th", "td"], recursive=False)
                        if _inline_text(cell)
                    ]
                    if cells:
                        emit(" | ".join(cells), surrounding_blank=False)
                out.append("")
            elif name in _BLOCK_CONTAINERS:
                walk(child)
            else:
                text = _squash(child.get_text(" ", strip=True))
                if text:
                    emit(text)

    walk(root)
    return title or "Untitled", _normalize("\n".join(out))


def _extract_pdf(data: bytes, filename: str, max_pages: int) -> tuple[str, str, dict[str, Any]]:
    if not data.startswith(b"%PDF-"):
        raise ExtractionError("file is not a valid PDF (missing %PDF- header)")
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # pypdf raises several parser exceptions
        raise ExtractionError(f"unreadable PDF: {exc}") from exc
    if reader.is_encrypted:
        raise ExtractionError("encrypted PDFs are not supported")
    if len(reader.pages) > max_pages:
        raise ExtractionError(f"PDF has more than the allowed {max_pages} pages")
    title = ""
    if reader.metadata and reader.metadata.title:
        title = _squash(str(reader.metadata.title))
    parts: list[str] = []
    for number, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""
        text = _normalize(page_text)
        if text:
            parts.append(f"# Page {number}\n\n{text}")
    return title or Path(filename).stem, "\n\n".join(parts), {"page_count": len(reader.pages)}


def extract_document(
    filename: str,
    data: bytes,
    *,
    source_url: str | None = None,
    source_path: str | None = None,
    max_pdf_pages: int = 200,
) -> ExtractedDocument:
    base = sanitize_filename(filename)
    suffix = Path(base).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ExtractionError(
            f"unsupported extension {suffix or '(none)'}; allowed: {sorted(ALLOWED_EXTENSIONS)}"
        )
    if not data:
        raise ExtractionError("empty file")
    if b"\x00" in data and suffix != ".pdf":
        raise ExtractionError("file contains NUL bytes")

    metadata: dict[str, Any] = {}
    if suffix == ".pdf":
        title, text, metadata = _extract_pdf(data, base, max_pdf_pages)
    elif suffix in {".html", ".htm"}:
        try:
            title, text = _extract_html(data)
        except Exception as exc:
            raise ExtractionError(f"unreadable HTML: {exc}") from exc
        metadata = {"extractor": "bs4-lxml"}
    else:
        try:
            decoded = data.decode("utf-8")
        except UnicodeDecodeError:
            decoded = data.decode("latin-1")
        title = Path(base).stem
        if suffix in {".md", ".markdown"}:
            for line in decoded.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip() or title
                    break
        text = _normalize(decoded)
        metadata = {"extractor": "text"}

    text = _normalize(text)
    if not text.strip():
        raise ExtractionError("no extractable text in document")
    return ExtractedDocument(
        title=_squash(title) or Path(base).stem,
        text=text,
        mime_type=MIME_BY_EXTENSION[suffix],
        source_url=source_url,
        source_path=source_path or base,
        metadata=metadata,
    )
