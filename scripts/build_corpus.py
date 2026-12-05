"""Build the CiteRAG corpus from PostgreSQL 16 documentation (ADR-001).

Usage: uv run python scripts/build_corpus.py --count 200
Writes data/raw/16/*.html, data/corpus.jsonl, data/SOURCES.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from citerag.extraction import ExtractionError, extract_document

BASE = "https://www.postgresql.org/docs/16/"
START = urljoin(BASE, "index.html")
LICENSE = "PostgreSQL License"
LICENSE_URL = "https://www.postgresql.org/about/licence/"
USER_AGENT = "CiteRAG-portfolio/0.1 (documentation corpus; contact: local)"
EXCLUDED = {
    "index.html",
    "bookindex.html",
    "genindex.html",
    "search.html",
    "legalnotice.html",
}


def fetch(url: str, retries: int = 3) -> bytes:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
            time.sleep(1.0 + attempt)
    raise RuntimeError(f"failed to fetch {url}: {last}")


def content_links(url: str, html: bytes) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    root = soup.find(id="docContent") or soup
    links: list[str] = []
    for anchor in root.find_all("a", href=True):
        href = str(anchor["href"])
        if "#" in href or not href.endswith(".html"):
            continue
        absolute = urljoin(url, href)
        parsed = urlparse(absolute)
        if parsed.netloc != "www.postgresql.org" or not parsed.path.startswith("/docs/16/"):
            continue
        name = parsed.path.rsplit("/", 1)[-1]
        if name in EXCLUDED:
            continue
        links.append(absolute)
    return links


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--delay", type=float, default=0.1)
    args = parser.parse_args()

    raw_dir = args.raw_dir
    page_dir = raw_dir / "16"
    page_dir.mkdir(parents=True, exist_ok=True)
    queue: deque[str] = deque([START])
    seen: set[str] = {START}
    entries: list[dict[str, object]] = []
    retrieved = date.today().isoformat()

    while queue and len(entries) < args.count:
        url = queue.popleft()
        filename = url.rsplit("/", 1)[-1]
        destination = page_dir / filename
        try:
            html = destination.read_bytes() if destination.exists() else fetch(url)
        except Exception as exc:
            print(f"SKIP {url}: {exc}")
            continue
        if not destination.exists():
            destination.write_bytes(html)
        try:
            document = extract_document(filename, html, source_url=url)
        except ExtractionError as exc:
            print(f"SKIP {url}: {exc}")
            continue
        for link in content_links(url, html):
            if link not in seen:
                seen.add(link)
                queue.append(link)
        if len(document.text) < 1000:
            print(f"SHORT {url}: {len(document.text)} chars")
            continue
        entries.append(
            {
                "file": f"16/{filename}",
                "url": url,
                "title": document.title,
                "license": LICENSE,
                "license_url": LICENSE_URL,
                "retrieved_at": retrieved,
                "raw_sha256": hashlib.sha256(html).hexdigest(),
                "doc_id": hashlib.sha256(url.encode()).hexdigest()[:16],
                "chars": len(document.text),
            }
        )
        print(f"[{len(entries):03d}] {document.title[:70]}")
        time.sleep(args.delay)

    manifest = Path("data/corpus.jsonl")
    manifest.write_text(
        "".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in entries),
        encoding="utf-8",
    )
    lines = [
        "# Corpus sources",
        "",
        f"Corpus: {len(entries)} pages from the PostgreSQL 16 documentation.",
        f"Retrieved: {retrieved}.",
        f"License: {LICENSE} ({LICENSE_URL}). Documentation is distributed under the same",
        "permissive license as PostgreSQL. See `data/LICENSE-POSTGRESQL.txt`.",
        "",
        "Selection: breadth-first crawl of `https://www.postgresql.org/docs/16/`, following",
        "documentation links inside the page content, skipping navigation/index pages and pages",
        "with less than 1,000 characters of extractable text. HTML is stored verbatim; text is",
        "extracted at ingestion time. Character offsets in chunks and gold spans index the",
        "extracted text, not the HTML bytes.",
        "",
        "| # | Title | Source | File | Retrieved | License |",
        "|---|-------|--------|------|-----------|---------|",
    ]
    for index, entry in enumerate(entries, start=1):
        title = str(entry["title"]).replace("|", "\\|")
        lines.append(
            f"| {index} | {title} | {entry['url']} | `{entry['file']}` | "
            f"{entry['retrieved_at']} | {LICENSE} |"
        )
    Path("data/SOURCES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(entries)} documents to {page_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
