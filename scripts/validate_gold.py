"""Validate the golden set and compute chunking-agnostic char-span gold labels.

Reads eval/golden_set.jsonl (quotes authored from docs), verifies every quote is an
exact substring of the extracted document text, and writes doc_id/char_start/char_end
into each evidence item. Fails loudly on any missing quote or schema problem.

Usage: uv run python scripts/validate_gold.py [--write]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from citerag.extraction import extract_document

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "corpus.jsonl"
GOLD = ROOT / "eval" / "golden_set.jsonl"
REQUIRED_TYPES = {
    "definition",
    "conceptual",
    "exact_identifier",
    "how_to",
    "comparison",
    "multi_hop",
    "unanswerable",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="update the golden set with spans")
    args = parser.parse_args()

    manifest = {
        json.loads(line)["file"]: json.loads(line)
        for line in MANIFEST.read_text(encoding="utf-8").splitlines()
    }
    rows = [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines()]
    texts: dict[str, str] = {}
    failures: list[str] = []
    ids: set[str] = set()

    for row in rows:
        question_id = row["id"]
        if question_id in ids:
            failures.append(f"{question_id}: duplicate id")
        ids.add(question_id)
        if row["type"] not in REQUIRED_TYPES:
            failures.append(f"{question_id}: unknown type {row['type']}")
        if row["split"] not in {"dev", "held_out"}:
            failures.append(f"{question_id}: bad split {row['split']}")
        evidence = row["evidence"]
        if row["answerable"] and not evidence:
            failures.append(f"{question_id}: answerable without evidence")
        if not row["answerable"] and evidence:
            failures.append(f"{question_id}: unanswerable with evidence")
        if not row["question"].strip():
            failures.append(f"{question_id}: empty question")
        for item in evidence:
            name = item["file"]
            if name not in manifest:
                failures.append(f"{question_id}: {name} not in manifest")
                continue
            if name not in texts:
                path = RAW / name
                texts[name] = extract_document(path.name, path.read_bytes()).text
            text = texts[name]
            start = text.find(item["quote"])
            if start < 0:
                failures.append(f"{question_id}: quote not found in {name}: {item['quote'][:60]}")
                continue
            end = start + len(item["quote"])
            item["doc_id"] = manifest[name]["doc_id"]
            item["char_start"] = start
            item["char_end"] = end

    counts = Counter((row["split"], row["type"]) for row in rows)
    print(f"questions: {len(rows)}")
    for (split, kind), count in sorted(counts.items()):
        print(f"  {split:8s} {kind:16s} {count}")
    answerable = sum(1 for row in rows if row["answerable"])
    print(f"answerable: {answerable}, unanswerable: {len(rows) - answerable}")

    if failures:
        print("\nFAILURES:")
        for failure in failures:
            print(f"  {failure}")
        return 1
    if args.write:
        GOLD.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
        print(f"wrote spans to {GOLD}")
    else:
        print("OK (run with --write to persist spans)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
