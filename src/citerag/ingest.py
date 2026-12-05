"""Ingestion service and CLI (`python -m citerag.ingest`)."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from citerag.chunking import ChunkDraft, chunk_document
from citerag.db import Database, create_engine
from citerag.embeddings import EmbeddingProvider, build_embedding_provider
from citerag.errors import BadRequestError
from citerag.extraction import ExtractionError, extract_document
from citerag.logging import configure_logging, get_logger
from citerag.repository import ChunkRepository
from citerag.schemas import ChunkStrategy
from citerag.settings import Settings

log = get_logger(__name__)


@dataclass(frozen=True)
class IngestResult:
    doc_id: str
    status: Literal["created", "updated", "unchanged"]
    chunks_created: int
    index_name: str
    strategy: ChunkStrategy


class IngestService:
    def __init__(
        self, *, database: Database, embeddings: EmbeddingProvider, settings: Settings
    ) -> None:
        self._database = database
        self._embeddings = embeddings
        self._settings = settings
        self._repo = ChunkRepository()

    async def ingest_bytes(
        self,
        *,
        filename: str,
        data: bytes,
        index_name: str,
        strategy: ChunkStrategy,
        source_url: str | None = None,
        source_path: str | None = None,
    ) -> IngestResult:
        if len(data) > self._settings.max_upload_bytes:
            raise BadRequestError("file exceeds the configured upload limit", code="file_too_large")
        try:
            document = extract_document(
                filename,
                data,
                source_url=source_url,
                source_path=source_path,
                max_pdf_pages=self._settings.max_pdf_pages,
            )
        except ExtractionError as exc:
            raise BadRequestError(str(exc), code="invalid_document") from exc

        content_hash = hashlib.sha256(document.text.encode("utf-8")).hexdigest()
        identity = source_url or f"upload://{filename}"
        doc_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]

        async with self._database.session() as session:
            existing = await self._repo.get_document(session, doc_id)
            state = await self._repo.get_ingest_state(session, doc_id, index_name)
            content_changed = existing is None or existing.content_hash != content_hash
            index_stale = (
                state is None
                or state.content_hash != content_hash
                or state.chunk_strategy != strategy
            )
            if not content_changed and not index_stale:
                return IngestResult(
                    doc_id=doc_id,
                    status="unchanged",
                    chunks_created=0,
                    index_name=index_name,
                    strategy=strategy,
                )

            drafts: list[ChunkDraft] = chunk_document(
                document.text,
                doc_id=doc_id,
                index_name=index_name,
                strategy=strategy,
                settings=self._settings,
            )
            if not drafts:
                raise BadRequestError("document produced no chunks", code="empty_document")
            await self._embeddings.warmup()
            embeddings = await self._embeddings.embed_documents([draft.text for draft in drafts])

            created = await self._repo.upsert_document(
                session,
                doc_id=doc_id,
                content_hash=content_hash,
                title=document.title,
                source_url=document.source_url,
                source_path=document.source_path,
                mime_type=document.mime_type,
                raw_text=document.text,
                metadata=document.metadata,
            )
            if content_changed:
                # Other indices' chunks point at the old raw_text and must not survive.
                await self._repo.delete_all_chunks(session, doc_id)
            await self._repo.replace_index_chunks(
                session,
                doc_id=doc_id,
                index_name=index_name,
                strategy=strategy,
                content_hash=content_hash,
                drafts=drafts,
                embeddings=embeddings,
            )
        status: Literal["created", "updated"] = (
            "created" if created or existing is None else "updated"
        )
        log.info(
            "ingest_complete",
            extra={
                "doc_id": doc_id,
                "status": status,
                "chunks": len(drafts),
                "index_name": index_name,
                "strategy": strategy,
            },
        )
        return IngestResult(
            doc_id=doc_id,
            status=status,
            chunks_created=len(drafts),
            index_name=index_name,
            strategy=strategy,
        )

    async def ingest_path(
        self,
        path: Path,
        *,
        index_name: str,
        strategy: ChunkStrategy,
        source_url: str | None = None,
    ) -> list[IngestResult]:
        files = (
            [path] if path.is_file() else sorted(item for item in path.rglob("*") if item.is_file())
        )
        results: list[IngestResult] = []
        for file_path in files:
            data = file_path.read_bytes()
            result = await self.ingest_bytes(
                filename=file_path.name,
                data=data,
                index_name=index_name,
                strategy=strategy,
                source_url=source_url,
                source_path=str(file_path),
            )
            results.append(result)
        return results


def _load_manifest(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists():
        return {}
    manifest: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        manifest[str(entry["file"]).replace("\\", "/")] = entry
    return manifest


def _find_manifest_entry(
    manifest: dict[str, dict[str, Any]], file_path: Path
) -> dict[str, Any] | None:
    posix = file_path.as_posix()
    for key, entry in manifest.items():
        if "/" in key:
            if posix == key or posix.endswith("/" + key):
                return entry
        elif file_path.name == key:
            return entry
    return None


async def _run(args: argparse.Namespace) -> int:
    overrides: dict[str, Any] = {"auth_required": False}
    if args.database_url:
        overrides["database_url"] = args.database_url
    if args.embedding_provider:
        overrides["embedding_provider"] = args.embedding_provider
    settings = Settings(**overrides)
    configure_logging(settings.log_level)
    database = Database(create_engine(settings))
    embeddings = build_embedding_provider(settings)
    service = IngestService(database=database, embeddings=embeddings, settings=settings)
    path = Path(args.path)
    manifest = _load_manifest(Path(args.manifest) if args.manifest else None)
    files = [path] if path.is_file() else sorted(item for item in path.rglob("*") if item.is_file())
    started = time.perf_counter()
    failures = 0
    totals: dict[str, int] = {"created": 0, "updated": 0, "unchanged": 0}
    chunks_total = 0
    try:
        await embeddings.warmup()
        skipped = 0
        for file_path in files:
            entry = _find_manifest_entry(manifest, file_path)
            if manifest and entry is None:
                # The manifest defines the corpus; raw extras must not enter the index.
                skipped += 1
                continue
            entry = entry or {}
            try:
                result = await service.ingest_bytes(
                    filename=file_path.name,
                    data=file_path.read_bytes(),
                    index_name=args.index_name or args.strategy,
                    strategy=args.strategy,
                    source_url=entry.get("url") or args.source_url,
                    source_path=file_path.as_posix(),
                )
                totals[result.status] = totals.get(result.status, 0) + 1
                chunks_total += result.chunks_created
            except (ExtractionError, BadRequestError) as exc:
                failures += 1
                log.error(
                    "ingest_failed",
                    extra={"file": file_path.as_posix(), "error": str(exc)},
                )
                if not args.continue_on_error:
                    return 1
        elapsed = time.perf_counter() - started
        log.info(
            "ingest_batch_complete",
            extra={
                "files": len(files) - skipped,
                "skipped_not_in_manifest": skipped,
                "chunks": chunks_total,
                "failures": failures,
                "statuses": totals,
                "elapsed_s": round(elapsed, 2),
                "index_name": args.index_name or args.strategy,
            },
        )
        print(
            json.dumps(
                {
                    "files": len(files),
                    "chunks": chunks_total,
                    "statuses": totals,
                    "failures": failures,
                    "elapsed_s": round(elapsed, 2),
                }
            )
        )
        return 1 if failures else 0
    finally:
        await database.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest documents into CiteRAG")
    parser.add_argument("--path", required=True, help="file or directory to ingest")
    parser.add_argument("--manifest", default="data/corpus.jsonl")
    parser.add_argument("--strategy", choices=["fixed", "semantic"], default="fixed")
    parser.add_argument("--index-name", default=None)
    parser.add_argument("--source-url", default=None)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--embedding-provider", choices=["local", "hosted", "fake"], default=None)
    parser.add_argument("--continue-on-error", action="store_true")
    args = parser.parse_args(argv)
    return asyncio.run(_run(args))


if __name__ == "__main__":
    sys.exit(main())
