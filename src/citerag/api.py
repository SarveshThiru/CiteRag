"""FastAPI application: middleware, auth, routes, typed error contracts."""

from __future__ import annotations

import asyncio
import re
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from citerag.answer import AnswerService
from citerag.db import Database, create_engine
from citerag.embeddings import EmbeddingProvider, build_embedding_provider
from citerag.errors import (
    AuthenticationError,
    BadRequestError,
    CiteRagError,
    PayloadTooLargeError,
    RateLimitError,
)
from citerag.extraction import sanitize_filename
from citerag.generation import Generator, build_generator
from citerag.ingest import IngestService
from citerag.logging import configure_logging, get_logger, request_id_var
from citerag.metrics import (
    ABSTENTIONS,
    ANSWER_COST,
    ERRORS,
    GUARD_TRIGGERED,
    HTTP_REQUESTS,
    INGEST_CHUNKS,
    INVALID_CITATIONS,
    REQUEST_LATENCY,
    SEARCH_RESULTS,
    metrics_payload,
    record_stage_latency,
)
from citerag.pricing import CostGuard, PricingTable
from citerag.rerank import Reranker, build_reranker
from citerag.retrieval import RetrievalService
from citerag.schemas import (
    AnswerRequest,
    AnswerResponse,
    ChunkStrategy,
    ErrorResponse,
    HealthResponse,
    IngestResponse,
    ReadinessChecks,
    ReadinessResponse,
    SearchRequest,
    SearchResponse,
)
from citerag.security import ApiKeyAuthenticator, TokenBucketLimiter
from citerag.settings import Settings

log = get_logger(__name__)

_METRIC_PATHS = {"/healthz", "/readyz", "/metrics", "/search", "/answer", "/ingest"}
_INDEX_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_REQUEST_ID_ALLOWED = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._:-")


def _metric_path(path: str) -> str:
    return path if path in _METRIC_PATHS else "other"


def _valid_request_id(value: str) -> bool:
    return 1 <= len(value) <= 128 and all(character in _REQUEST_ID_ALLOWED for character in value)


def _error_json(status: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(
        error={"code": code, "message": message, "request_id": request_id_var.get()}
    )
    return JSONResponse(status_code=status, content=body.model_dump())


class RequestContextMiddleware:
    """Request IDs, structured access logs, and HTTP metrics. Never logs query/document bodies."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"x-request-id", b"").decode("latin-1", errors="ignore")
        request_id = supplied if _valid_request_id(supplied) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_holder = {"status": 500, "started": False}
        path = _metric_path(scope.get("path", "other"))

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = int(message["status"])
                status_holder["started"] = True
                raw_headers = list(message.get("headers", []))
                raw_headers.append((b"x-request-id", request_id.encode("latin-1")))
                message["headers"] = raw_headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = (time.perf_counter() - started) * 1000.0
            method = scope.get("method", "?")
            HTTP_REQUESTS.labels(
                method=method, path=path, status=str(status_holder["status"])
            ).inc()
            REQUEST_LATENCY.labels(path=path).observe(duration_ms)
            log.info(
                "http_request",
                extra={
                    "method": method,
                    "path": path,
                    "status": status_holder["status"],
                    "duration_ms": round(duration_ms, 2),
                },
            )
            request_id_var.reset(token)


class _BodyTooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """Cap request bytes even when Content-Length is absent (chunked bodies)."""

    def __init__(self, app: ASGIApp, max_body: int, ingest_max_body: int) -> None:
        self.app = app
        self.max_body = max_body
        self.ingest_max_body = ingest_max_body

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        limit = self.ingest_max_body if path == "/ingest" else self.max_body
        headers = dict(scope.get("headers", []))
        raw_length = headers.get(b"content-length")
        if raw_length:
            try:
                if int(raw_length) > limit:
                    await self._reject(send, scope)
                    return
            except ValueError:
                await self._reject(send, scope)
                return
        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _BodyTooLarge
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLarge:
            if not response_started:
                await self._reject(send, scope)

    @staticmethod
    async def _reject(send: Send, scope: Scope) -> None:
        response = _error_json(
            413, "payload_too_large", "request body exceeds the configured limit"
        )
        await response(
            scope,
            _empty_receive,
            send,
        )


async def _empty_receive() -> Message:
    return {"type": "http.request", "body": b"", "more_body": False}


@dataclass
class Services:
    settings: Settings
    database: Database
    embeddings: EmbeddingProvider
    reranker: Reranker
    generator: Generator
    retrieval: RetrievalService
    ingest: IngestService
    answer: AnswerService
    pricing: PricingTable


def create_app(
    settings: Settings | None = None,
    *,
    embeddings: EmbeddingProvider | None = None,
    reranker: Reranker | None = None,
    generator: Generator | None = None,
) -> FastAPI:
    resolved = settings or Settings()
    pricing = PricingTable.load(resolved.pricing_path)
    database = Database(create_engine(resolved))
    embedding_provider = embeddings or build_embedding_provider(resolved)
    reranker_provider = reranker or build_reranker(resolved)
    generator_provider = generator or build_generator(resolved)
    cost_guard = CostGuard(database, resolved)
    retrieval = RetrievalService(
        database=database,
        embeddings=embedding_provider,
        reranker=reranker_provider,
        settings=resolved,
    )
    ingest_service = IngestService(
        database=database, embeddings=embedding_provider, settings=resolved
    )
    answer_service = AnswerService(
        retrieval=retrieval,
        generator=generator_provider,
        pricing=pricing,
        cost_guard=cost_guard,
        settings=resolved,
    )
    services = Services(
        settings=resolved,
        database=database,
        embeddings=embedding_provider,
        reranker=reranker_provider,
        generator=generator_provider,
        retrieval=retrieval,
        ingest=ingest_service,
        answer=answer_service,
        pricing=pricing,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        configure_logging(resolved.log_level)
        results = await asyncio.gather(
            embedding_provider.warmup(), reranker_provider.warmup(), return_exceptions=True
        )
        for name, result in zip(("embedding", "reranker"), results, strict=True):
            if isinstance(result, BaseException):
                log.error("model_warmup_failed", extra={"model_kind": name})
        yield
        await generator_provider.aclose()
        await database.dispose()

    app = FastAPI(
        title="CiteRAG",
        version=resolved.version,
        description=(
            "Citation-grounded hybrid retrieval and answering over PostgreSQL documentation."
        ),
        lifespan=lifespan,
    )
    app.state.services = services

    authenticator = ApiKeyAuthenticator(resolved)
    limiter = TokenBucketLimiter(resolved.rate_limit_per_minute, resolved.rate_limit_burst)

    async def protected(
        x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    ) -> str:
        principal = authenticator.authenticate(x_api_key)
        if not await limiter.allow(principal):
            raise RateLimitError("rate limit exceeded; retry later")
        return principal

    app.add_middleware(
        BodyLimitMiddleware,
        max_body=resolved.max_request_bytes,
        ingest_max_body=resolved.max_upload_bytes + 1_048_576,
    )
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(CiteRagError)
    async def cite_rag_error_handler(request: Request, exc: CiteRagError) -> JSONResponse:
        ERRORS.labels(code=exc.code).inc()
        level = log.error if exc.status_code >= 500 else log.warning
        level(
            "api_error",
            extra={
                "code": exc.code,
                "status": exc.status_code,
                "path": _metric_path(request.url.path),
            },
        )
        if isinstance(exc, AuthenticationError):
            return JSONResponse(
                status_code=exc.status_code,
                content=ErrorResponse(
                    error={
                        "code": exc.code,
                        "message": exc.message,
                        "request_id": request_id_var.get(),
                    }
                ).model_dump(),
                headers={"WWW-Authenticate": "X-API-Key"},
            )
        return _error_json(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        ERRORS.labels(code="validation_error").inc()
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        return _error_json(422, "validation_error", details or "invalid request")

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        ERRORS.labels(code=code).inc()
        return _error_json(exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, _exc: Exception) -> JSONResponse:
        ERRORS.labels(code="internal_error").inc()
        log.exception("unhandled_error", extra={"path": _metric_path(request.url.path)})
        return _error_json(500, "internal_error", "internal server error")

    @app.get("/healthz", response_model=HealthResponse, tags=["ops"])
    async def healthz() -> HealthResponse:
        return HealthResponse(status="ok", version=resolved.version)

    @app.get("/readyz", response_model=ReadinessResponse, tags=["ops"])
    async def readyz() -> JSONResponse:
        database_ok = False
        try:
            async with asyncio.timeout(2.0):
                async with database.session() as session:
                    await session.execute(text("SELECT 1"))
            database_ok = True
        except Exception:
            database_ok = False
        checks = ReadinessChecks(
            database=database_ok,
            embedding_model=embedding_provider.ready,
            reranker=reranker_provider.ready,
        )
        ready = all(checks.model_dump().values())
        response = ReadinessResponse(status="ready" if ready else "not_ready", checks=checks)
        return JSONResponse(
            status_code=200 if ready else 503,
            content=response.model_dump(),
        )

    @app.get("/metrics", tags=["ops"], include_in_schema=False)
    async def metrics(_principal: str = Depends(protected)) -> Response:
        return Response(content=metrics_payload(), media_type=CONTENT_TYPE_LATEST)

    @app.post("/search", response_model=SearchResponse, tags=["retrieval"])
    async def search(
        body: SearchRequest,
        _principal: str = Depends(protected),
    ) -> SearchResponse:
        outcome = await services.retrieval.search(body)
        record_stage_latency(outcome.latency_ms)
        SEARCH_RESULTS.observe(len(outcome.results))
        return SearchResponse(
            query_sha256=outcome.query_sha256,
            index_name=outcome.index_name,
            fusion=outcome.fusion,
            rerank=outcome.rerank,
            results=[result.to_schema() for result in outcome.results],
            latency_ms={
                "embed_ms": outcome.latency_ms["embed"],
                "dense_ms": outcome.latency_ms["dense"],
                "lexical_ms": outcome.latency_ms["lexical"],
                "fusion_ms": outcome.latency_ms["fusion"],
                "rerank_ms": outcome.latency_ms["rerank"],
                "total_ms": outcome.latency_ms["total"],
            },
            stage_counts=outcome.stage_counts,
        )

    @app.post("/answer", response_model=AnswerResponse, tags=["answering"])
    async def answer(
        body: AnswerRequest,
        _principal: str = Depends(protected),
    ) -> AnswerResponse:
        response = await services.answer.answer(body)
        record_stage_latency(response.latency_ms.model_dump())
        if response.abstained:
            ABSTENTIONS.inc()
        if response.invalid_citation:
            INVALID_CITATIONS.inc()
        if response.guard_triggered:
            GUARD_TRIGGERED.inc()
        ANSWER_COST.inc(response.cost_usd)
        return response

    @app.post("/ingest", response_model=IngestResponse, tags=["ingestion"])
    async def ingest(
        file: Annotated[UploadFile, File()],
        strategy: Annotated[ChunkStrategy, Form()] = "fixed",
        index_name: Annotated[str | None, Form()] = None,
        source_url: Annotated[str | None, Form()] = None,
        _principal: str = Depends(protected),
    ) -> IngestResponse:
        if index_name is None:
            index_name = strategy
        if not _INDEX_NAME.fullmatch(index_name):
            raise BadRequestError("invalid index_name", code="invalid_index_name")
        if source_url:
            source_url = source_url.strip()
            parsed = urlparse(source_url)
            if len(source_url) > 2000 or parsed.scheme not in {"http", "https"}:
                raise BadRequestError(
                    "source_url must be an http(s) URL", code="invalid_source_url"
                )
        original = file.filename or "upload"
        try:
            filename = sanitize_filename(original)
        except Exception as exc:
            raise BadRequestError("invalid filename", code="invalid_filename") from exc
        total = 0
        chunks: list[bytes] = []
        while chunk := await file.read(64 * 1024):
            total += len(chunk)
            if total > resolved.max_upload_bytes:
                raise PayloadTooLargeError("upload exceeds the configured limit")
            chunks.append(chunk)
        result = await services.ingest.ingest_bytes(
            filename=filename,
            data=b"".join(chunks),
            index_name=index_name,
            strategy=strategy,
            source_url=source_url,
            source_path=filename,
        )
        INGEST_CHUNKS.inc(result.chunks_created)
        return IngestResponse(
            doc_id=result.doc_id,
            status=result.status,
            chunks_created=result.chunks_created,
            index_name=result.index_name,
            strategy=result.strategy,
        )

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"service": "citerag", "docs": "/docs", "health": "/healthz"}

    return app
