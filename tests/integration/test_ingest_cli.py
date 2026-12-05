"""Ingestion CLI/batch behavior: manifest filtering, failure handling, directory ingest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest
from sqlalchemy import text

from citerag.db import Database
from citerag.embeddings import FakeEmbeddingProvider
from citerag.ingest import IngestService, _load_manifest, _run
from citerag.settings import Settings

pytestmark = pytest.mark.integration


def make_args(
    tmp_path: Path,
    *,
    manifest: Path | None,
    database_url: str,
    continue_on_error: bool = False,
) -> argparse.Namespace:
    return argparse.Namespace(
        path=str(tmp_path),
        manifest=str(manifest) if manifest else None,
        strategy="fixed",
        index_name="fixed",
        source_url=None,
        database_url=database_url,
        embedding_provider="fake",
        continue_on_error=continue_on_error,
    )


async def test_run_ingests_only_manifest_files_and_is_idempotent(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    clean_db: None,
    database: Database,
    database_url: str,
) -> None:
    (tmp_path / "a.md").write_text("# A\n\nIndexes are useful.\n", encoding="utf-8")
    (tmp_path / "extra.md").write_text("# Extra\n\nNot in the manifest.\n", encoding="utf-8")
    manifest = tmp_path.parent / f"{tmp_path.name}-manifest.jsonl"
    manifest.write_text(
        json.dumps({"file": "a.md", "url": "https://example.test/a", "doc_id": "x"}) + "\n",
        encoding="utf-8",
    )
    args = make_args(tmp_path, manifest=manifest, database_url=database_url)

    assert await _run(args) == 0
    output = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert output["files"] == 2
    assert output["statuses"]["created"] == 1

    async with database.session() as session:
        rows = (
            await session.execute(
                text(
                    "select source_url, count(*) from documents d "
                    "join chunks c using (doc_id) group by 1"
                )
            )
        ).all()
    assert rows == [("https://example.test/a", 1)]

    assert await _run(args) == 0
    second = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert second["statuses"]["unchanged"] == 1, second
    assert second["chunks"] == 0


async def test_run_reports_failures_and_continue_on_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    clean_db: None,
    database_url: str,
) -> None:
    (tmp_path / "bad.exe").write_text("MZ", encoding="utf-8")
    manifest = tmp_path.parent / f"{tmp_path.name}-manifest.jsonl"
    manifest.write_text(json.dumps({"file": "bad.exe"}) + "\n", encoding="utf-8")

    stop = make_args(tmp_path, manifest=manifest, database_url=database_url)
    assert await _run(stop) == 1
    capsys.readouterr()

    keep_going = make_args(
        tmp_path, manifest=manifest, database_url=database_url, continue_on_error=True
    )
    assert await _run(keep_going) == 1
    output = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert output["failures"] == 1


async def test_ingest_path_walks_directories(
    clean_db: None,
    database: Database,
    fake_embeddings: FakeEmbeddingProvider,
    settings: Settings,
    tmp_path: Path,
) -> None:
    (tmp_path / "one.md").write_text("# One\n\nFirst document.\n", encoding="utf-8")
    (tmp_path / "two.md").write_text("# Two\n\nSecond document.\n", encoding="utf-8")
    service = IngestService(database=database, embeddings=fake_embeddings, settings=settings)

    results = await service.ingest_path(tmp_path, index_name="fixed", strategy="fixed")
    assert len(results) == 2
    assert {result.status for result in results} == {"created"}

    single = await service.ingest_path(tmp_path / "one.md", index_name="fixed", strategy="fixed")
    assert len(single) == 1
    assert single[0].status == "unchanged"


def test_load_manifest_handles_missing_and_blank_lines(tmp_path: Path) -> None:
    assert _load_manifest(None) == {}
    assert _load_manifest(tmp_path / "missing.jsonl") == {}
    path = tmp_path / "manifest.jsonl"
    path.write_text('\n{"file": "a\\\\b.md"}\n\n', encoding="utf-8")
    assert _load_manifest(path)["a/b.md"] == {"file": "a\\b.md"}
