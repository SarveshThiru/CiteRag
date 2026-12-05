"""Guard rails for the golden set: split mix, quote exactness, and computed spans."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from citerag.extraction import extract_document

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "eval" / "golden_set.jsonl"
MANIFEST = ROOT / "data" / "corpus.jsonl"
RAW = ROOT / "data" / "raw"


def load_rows() -> list[dict[str, object]]:
    return [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines()]


def test_golden_set_shape_and_split() -> None:
    rows = load_rows()
    assert 40 <= len(rows) <= 50
    splits = Counter(row["split"] for row in rows)
    assert splits == {"dev": 30, "held_out": 15}
    kinds = {str(row["type"]) for row in rows}
    assert {
        "definition",
        "conceptual",
        "exact_identifier",
        "how_to",
        "comparison",
        "multi_hop",
        "unanswerable",
    } <= kinds
    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    assert len(unanswerable) == 6
    assert all(row["evidence"] == [] for row in unanswerable)
    assert all(row["evidence"] for row in answerable)
    assert len({str(row["id"]) for row in rows}) == len(rows)


def test_gold_quotes_are_exact_and_spans_match() -> None:
    manifest = {
        json.loads(line)["file"]: json.loads(line)
        for line in MANIFEST.read_text(encoding="utf-8").splitlines()
    }
    texts: dict[str, str] = {}
    for row in load_rows():
        for item in row["evidence"]:  # type: ignore[union-attr]
            name = str(item["file"])
            assert name in manifest
            if name not in texts:
                path = RAW / name
                texts[name] = extract_document(path.name, path.read_bytes()).text
            body = texts[name]
            start = int(item["char_start"])
            end = int(item["char_end"])
            assert body[start:end] == item["quote"]
            assert item["doc_id"] == manifest[name]["doc_id"]
