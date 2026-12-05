"""Prometheus metrics (single-process registry)."""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

REGISTRY = CollectorRegistry(auto_describe=True)

HTTP_REQUESTS = Counter(
    "citerag_http_requests_total",
    "HTTP requests by method, normalized path and status",
    ["method", "path", "status"],
    registry=REGISTRY,
)
REQUEST_LATENCY = Histogram(
    "citerag_request_duration_ms",
    "HTTP request duration in milliseconds",
    ["path"],
    buckets=(5, 10, 25, 50, 100, 200, 300, 500, 1000, 2000, 4000, 8000),
    registry=REGISTRY,
)
STAGE_LATENCY = Histogram(
    "citerag_stage_latency_ms",
    "Retrieval/answer stage latency in milliseconds",
    ["stage"],
    buckets=(1, 2, 5, 10, 25, 50, 100, 200, 300, 500, 1000, 2000, 4000, 8000),
    registry=REGISTRY,
)
SEARCH_RESULTS = Histogram(
    "citerag_search_results",
    "Number of results returned by /search",
    buckets=(0, 1, 3, 5, 10, 20),
    registry=REGISTRY,
)
INGEST_CHUNKS = Counter(
    "citerag_ingest_chunks_total", "Chunks created by ingestion", registry=REGISTRY
)
ABSTENTIONS = Counter("citerag_abstentions_total", "Answers that abstained", registry=REGISTRY)
INVALID_CITATIONS = Counter(
    "citerag_invalid_citations_total",
    "Answers containing at least one invalid citation marker",
    registry=REGISTRY,
)
GUARD_TRIGGERED = Counter(
    "citerag_output_guard_total", "Outputs scrubbed by the secret/sentinel guard", registry=REGISTRY
)
ANSWER_COST = Counter(
    "citerag_answer_cost_usd_total", "Cumulative generation cost in USD", registry=REGISTRY
)
ERRORS = Counter("citerag_errors_total", "Typed application errors", ["code"], registry=REGISTRY)


def metrics_payload() -> bytes:
    return generate_latest(REGISTRY)


def record_stage_latency(latency_ms: dict[str, float]) -> None:
    for stage, value in latency_ms.items():
        if stage != "total":
            STAGE_LATENCY.labels(stage=stage).observe(max(0.0, value))
