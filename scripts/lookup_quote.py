"""Authoring aid: find candidate gold quotes with exact offsets in extracted text.

Usage: uv run python scripts/lookup_quote.py 16/indexes-intro.html "B-tree"
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from citerag.extraction import extract_document


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("pattern")
    parser.add_argument("--context", type=int, default=120)
    args = parser.parse_args()
    path = Path("data/raw") / args.file
    document = extract_document(path.name, path.read_bytes())
    text = document.text
    for match in re.finditer(args.pattern, text, flags=re.IGNORECASE):
        start = max(0, match.start() - args.context)
        end = min(len(text), match.end() + args.context)
        print(f"--- {start}:{end} ---")
        print(text[start:end].replace("\n", "\\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
