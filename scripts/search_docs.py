"""Authoring aid: search extracted corpus text and print exact quotes with offsets.

Usage: uv run python scripts/search_docs.py "phrase" [--files indexes,textsearch]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from citerag.extraction import extract_document

RAW = Path("data/raw")
MANIFEST = Path("data/corpus.jsonl")


def sentences(text: str) -> list[tuple[int, int, str]]:
    spans: list[tuple[int, int, str]] = []
    start = 0
    for match in re.finditer(r"(?<=[.!?])\s+|\n{2,}", text):
        end = match.start()
        quote = text[start:end].strip()
        if quote:
            offset = start + len(text[start:end]) - len(text[start:end].lstrip())
            spans.append((offset, offset + len(quote), quote))
        start = match.end()
    quote = text[start:].strip()
    if quote:
        offset = start + len(text[start:]) - len(text[start:].lstrip())
        spans.append((offset, offset + len(quote), quote))
    return spans


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pattern")
    parser.add_argument("--files", default="")
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args()
    pattern = re.compile(args.pattern, re.IGNORECASE)
    allowed = {item.strip() for item in args.files.split(",") if item.strip()}
    shown = 0
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        name = str(entry["file"])
        if allowed and not any(key in name for key in allowed):
            continue
        path = RAW / name
        text = extract_document(path.name, path.read_bytes()).text
        for start, end, quote in sentences(text):
            if not pattern.search(quote):
                continue
            print(f"{name}:{start}:{end}\t{quote}")
            shown += 1
            if shown >= args.limit:
                return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
