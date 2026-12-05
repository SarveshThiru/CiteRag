"""Argument parsing for the ingestion CLI, without touching a database."""

from __future__ import annotations

import argparse
from pathlib import Path

from citerag import ingest


def test_manifest_lookup_does_not_confuse_suffixes() -> None:
    manifest = {"a.md": {"file": "a.md"}, "16/indexes.html": {"file": "16/indexes.html"}}
    assert ingest._find_manifest_entry(manifest, Path("/tmp/docs/a.md")) is not None
    assert ingest._find_manifest_entry(manifest, Path("/tmp/docs/extra.md")) is None
    assert ingest._find_manifest_entry(manifest, Path("/tmp/16/indexes.html")) is not None
    assert ingest._find_manifest_entry(manifest, Path("/tmp/other/indexes.html")) is None


def test_main_parses_arguments_and_returns_run_code(
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    captured: dict[str, argparse.Namespace] = {}

    async def fake_run(args: argparse.Namespace) -> int:
        captured["args"] = args
        return 7

    monkeypatch.setattr(ingest, "_run", fake_run)
    code = ingest.main(
        [
            "--path",
            "data/raw",
            "--manifest",
            "data/corpus.jsonl",
            "--strategy",
            "semantic",
            "--index-name",
            "semantic",
            "--embedding-provider",
            "fake",
            "--continue-on-error",
        ]
    )
    assert code == 7
    args = captured["args"]
    assert args.path == "data/raw"
    assert args.strategy == "semantic"
    assert args.index_name == "semantic"
    assert args.embedding_provider == "fake"
    assert args.continue_on_error is True
