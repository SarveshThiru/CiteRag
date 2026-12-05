"""Persistence adapters.

All SQL is parameterized; no string-built SQL (G6 enforces this by grep).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from citerag.chunking import ChunkDraft
from citerag.lexical import RankedId
from citerag.models import Chunk, Document, IngestState, UsageEvent


@dataclass(frozen=True)
class ChunkRecord:
    chunk_id: str
    doc_id: str
    doc_title: str
    source_url: str | None
    section_path: str
    text: str
    char_start: int
    char_end: int


@dataclass(frozen=True)
class DenseHit:
    chunk_id: str
    score: float


class ChunkRepository:
    async def get_document(self, session: AsyncSession, doc_id: str) -> Document | None:
        return await session.get(Document, doc_id)

    async def get_ingest_state(
        self, session: AsyncSession, doc_id: str, index_name: str
    ) -> IngestState | None:
        return await session.get(IngestState, (doc_id, index_name))

    async def upsert_document(
        self,
        session: AsyncSession,
        *,
        doc_id: str,
        content_hash: str,
        title: str,
        source_url: str | None,
        source_path: str | None,
        mime_type: str,
        raw_text: str,
        metadata: dict[str, Any],
    ) -> bool:
        document = await session.get(Document, doc_id)
        created = document is None
        if document is None:
            document = Document(
                doc_id=doc_id,
                content_hash=content_hash,
                title=title,
                source_url=source_url,
                source_path=source_path,
                mime_type=mime_type,
                raw_text=raw_text,
                doc_metadata=metadata,
            )
            session.add(document)
        else:
            document.content_hash = content_hash
            document.title = title
            document.source_url = source_url
            document.source_path = source_path
            document.mime_type = mime_type
            document.raw_text = raw_text
            document.doc_metadata = metadata
            document.updated_at = datetime.now(UTC)
        return created

    async def delete_all_chunks(self, session: AsyncSession, doc_id: str) -> None:
        await session.execute(delete(Chunk).where(Chunk.doc_id == doc_id))
        await session.execute(delete(IngestState).where(IngestState.doc_id == doc_id))

    async def replace_index_chunks(
        self,
        session: AsyncSession,
        *,
        doc_id: str,
        index_name: str,
        strategy: str,
        content_hash: str,
        drafts: Sequence[ChunkDraft],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        await session.execute(
            delete(Chunk).where(Chunk.doc_id == doc_id, Chunk.index_name == index_name)
        )
        rows: list[dict[str, Any]] = [
            {
                "chunk_id": draft.chunk_id,
                "doc_id": doc_id,
                "index_name": index_name,
                "strategy": strategy,
                "ordinal": draft.ordinal,
                "text": draft.text,
                "token_count": draft.token_count,
                "char_start": draft.char_start,
                "char_end": draft.char_end,
                "section_path": draft.section_path,
                "embedding": list(embedding),
            }
            for draft, embedding in zip(drafts, embeddings, strict=True)
        ]
        if rows:
            await session.execute(insert(Chunk), rows)
        statement = pg_insert(IngestState).values(
            doc_id=doc_id,
            index_name=index_name,
            chunk_strategy=strategy,
            content_hash=content_hash,
            chunk_count=len(rows),
            updated_at=datetime.now(UTC),
        )
        statement = statement.on_conflict_do_update(
            index_elements=[IngestState.doc_id, IngestState.index_name],
            set_={
                "chunk_strategy": strategy,
                "content_hash": content_hash,
                "chunk_count": len(rows),
                "updated_at": datetime.now(UTC),
            },
        )
        await session.execute(statement)

    async def dense_search(
        self, session: AsyncSession, index_name: str, embedding: Sequence[float], limit: int
    ) -> list[DenseHit]:
        distance = Chunk.embedding.cosine_distance(list(embedding))
        statement = (
            select(Chunk.chunk_id, distance.label("distance"))
            .where(Chunk.index_name == index_name)
            .order_by(distance.asc(), Chunk.chunk_id.asc())
            .limit(limit)
        )
        rows = (await session.execute(statement)).all()
        return [DenseHit(chunk_id=row[0], score=1.0 - float(row[1])) for row in rows]

    async def lexical_fts(
        self, session: AsyncSession, query: str, index_name: str, limit: int
    ) -> list[RankedId]:
        tsquery = func.websearch_to_tsquery("english", query)
        rank = func.ts_rank_cd(Chunk.tsv, tsquery)
        statement = (
            select(Chunk.chunk_id, rank.label("rank"))
            .where(Chunk.index_name == index_name, Chunk.tsv.op("@@")(tsquery))
            .order_by(rank.desc(), Chunk.chunk_id.asc())
            .limit(limit)
        )
        rows = (await session.execute(statement)).all()
        return [RankedId(chunk_id=row[0], score=float(row[1])) for row in rows]

    async def all_chunk_texts(
        self, session: AsyncSession, index_name: str
    ) -> list[tuple[str, str]]:
        statement = (
            select(Chunk.chunk_id, Chunk.text)
            .where(Chunk.index_name == index_name)
            .order_by(Chunk.chunk_id.asc())
        )
        rows = (await session.execute(statement)).all()
        return [(row[0], row[1]) for row in rows]

    async def chunk_index_stats(self, session: AsyncSession, index_name: str) -> tuple[int, str]:
        statement = (
            select(func.count(Chunk.chunk_id), func.max(Document.updated_at))
            .join(Document, Document.doc_id == Chunk.doc_id)
            .where(Chunk.index_name == index_name)
        )
        row = (await session.execute(statement)).one()
        newest = row[1]
        return int(row[0]), newest.isoformat() if isinstance(newest, datetime) else ""

    async def get_records(
        self, session: AsyncSession, chunk_ids: Sequence[str]
    ) -> dict[str, ChunkRecord]:
        if not chunk_ids:
            return {}
        statement = (
            select(
                Chunk.chunk_id,
                Chunk.doc_id,
                Document.title,
                Document.source_url,
                Chunk.section_path,
                Chunk.text,
                Chunk.char_start,
                Chunk.char_end,
            )
            .join(Document, Document.doc_id == Chunk.doc_id)
            .where(Chunk.chunk_id.in_(list(chunk_ids)))
        )
        rows = (await session.execute(statement)).all()
        records = {
            row[0]: ChunkRecord(
                chunk_id=row[0],
                doc_id=row[1],
                doc_title=row[2],
                source_url=row[3],
                section_path=row[4],
                text=row[5],
                char_start=row[6],
                char_end=row[7],
            )
            for row in rows
        }
        return records

    async def list_documents(self, session: AsyncSession) -> list[Document]:
        statement = select(Document).order_by(Document.doc_id.asc())
        return list((await session.scalars(statement)).all())

    async def count_chunks(self, session: AsyncSession, index_name: str) -> int:
        statement = select(func.count(Chunk.chunk_id)).where(Chunk.index_name == index_name)
        return int((await session.execute(statement)).scalar_one())

    async def record_usage(
        self,
        session: AsyncSession,
        *,
        kind: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
    ) -> None:
        session.add(
            UsageEvent(
                kind=kind,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=Decimal(str(cost_usd)),
            )
        )

    async def cost_since(self, session: AsyncSession, since: datetime) -> float:
        statement = select(func.coalesce(func.sum(UsageEvent.cost_usd), 0)).where(
            UsageEvent.created_at >= since
        )
        return float((await session.execute(statement)).scalar_one())
