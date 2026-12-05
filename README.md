# CiteRAG

Citation-grounded hybrid RAG over the PostgreSQL 16 documentation, with a reproducible
retrieval/answer evaluation harness.

**Stack:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, Postgres 16 +
pgvector (HNSW), local BGE-small embeddings, Postgres FTS + BM25, RRF/weighted fusion,
cross-encoder reranking, Anthropic (or deterministic fake) generation.

## Status

Tier-1 retrieval evaluation on the 30-question dev split (real BGE-small + cross-encoder,
320 documents, 1,869 fixed / 2,338 semantic chunks):

| Gate | Result | Threshold | Status |
|---|---|---|---|
| fixed recall@5 (hybrid+rerank) | 0.962 | ≥ 0.75 | PASS |
| fixed MRR | 0.828 | ≥ 0.55 | PASS |
| semantic recall@5 (hybrid+rerank) | 1.000 | ≥ 0.75 | PASS |
| semantic MRR | 0.888 | ≥ 0.55 | PASS |
| p95 latency, 200 warm requests | 2,512 ms | ≤ 3,000 ms | PASS |

Held-out (never tuned): hybrid+rerank recall@5 is 1.000 for both indices vs 0.923 for
dense-only. Full numbers and ablation matrix: **[docs/RESULTS.md](docs/RESULTS.md)**.
Tier-2 answer-quality evaluation is **BLOCKED** without `ANTHROPIC_API_KEY`; the harness
reports that instead of inventing numbers.

## Architecture

```mermaid
flowchart LR
    A[HTML / MD / PDF] --> B[Extract text + offsets]
    B --> C{Chunking}
    C -->|fixed 400 tok / 15% overlap| D[(chunks)]
    C -->|semantic headings/paragraphs| D
    D --> E[BGE-small 384d]
    E --> F[(pgvector HNSW)]
    D --> G[(tsvector GIN)]
    Q[Query] --> H[Dense top-50]
    Q --> I[Lexical top-50: FTS or BM25]
    H --> J[RRF or weighted fusion]
    I --> J
    J --> K[Cross-encoder top-30]
    K --> L[Top-5 evidence]
    L --> M[Prompt with delimited docs]
    M --> N[Generator]
    N --> O[Citation validation + retry-once + abstention]
```

Key properties:

- **Exact provenance.** Every chunk stores `char_start`/`char_end` into the normalized
  `documents.raw_text`; citations quote a span from the cited chunk. Gold labels use the
  same doc+span space, independent of chunking.
- **Two chunkers side by side.** `index_name` isolates fixed and semantic indices in the
  same tables, so retrieval ablations compare them without re-ingesting.
- **Idempotent ingestion.** `sha256(source_url)[:16]` is the document ID; content hashes
  dedupe unchanged files and delete/rebuild chunks for changed ones.
- **Citation enforcement.** Unknown citation IDs are stripped; if any were invalid the
  generator is retried once, then the answer abstains when uncited. The response reports
  `citation_validity_rate`, `uncited_sentence_count`, retry/abstention flags and cost.
- **Cost and input guards.** SHA-256 API-key hashes with constant-time compare, per-key
  token buckets, body/upload limits, no URL ingestion (no SSRF), daily USD circuit
  breaker, deduplicated `usage_events`.
- **Honest evaluation.** Retrieval metrics are deterministic from gold spans; the LLM
  judge is separate from the generator and versioned; small samples get bootstrap CIs;
  held-out questions are never tuned on.

Design log and ADRs: [docs/PLAN.md](docs/PLAN.md). Build loop and gate dashboard:
[docs/LOOP_LOG.md](docs/LOOP_LOG.md). Security model: [SECURITY.md](SECURITY.md).
Interview walkthrough: [INTERVIEW.md](INTERVIEW.md).

## Quickstart

Prerequisites: Docker Desktop (with Compose) and [uv](https://docs.astral.sh/uv/).
The Makefile assumes a POSIX shell (Linux, macOS, WSL); `make security` also needs
`gitleaks` and `trivy` on `PATH`.

```bash
cp .env.example .env
docker compose up -d --build      # Postgres + API (non-root, read-only, healthcheck)
make ingest                       # fixed + semantic indices, local BGE (first run downloads ~200 MB)
make eval                         # Tier-1 retrieval gates
curl -s localhost:8000/readyz
```

The API is at `http://localhost:8000`; Postgres is published on `localhost:5433`.
The demo key from `.env.example` is literally `dev-key` — change the SHA-256 hash before
exposing anything.

```bash
curl -s -X POST localhost:8000/search \
  -H 'X-API-Key: dev-key' -H 'Content-Type: application/json' \
  -d '{"query":"How do I create a partial index?","index_name":"semantic","rerank":true}'

curl -s -X POST localhost:8000/answer \
  -H 'X-API-Key: dev-key' -H 'Content-Type: application/json' \
  -d '{"query":"How do I create a partial index?","index_name":"semantic","rerank":true}'
```

`/search` exposes every stage toggle (`dense`, `lexical`, `fusion`, `rerank`) and returns
per-stage scores and latency. `/answer` returns exact citation IDs and quote spans.
The default generator is the deterministic `FakeGenerator`; set
`CITERAG_GENERATOR_PROVIDER=anthropic` and `ANTHROPIC_API_KEY` for real answers.

### Without Docker for the app

```bash
docker compose up -d db
uv sync --all-groups
uv run alembic upgrade head
uv run python -m citerag.ingest --path data/raw --manifest data/corpus.jsonl \
  --strategy fixed --index-name fixed --embedding-provider local --continue-on-error
uv run python -m citerag.ingest --path data/raw --manifest data/corpus.jsonl \
  --strategy semantic --index-name semantic --embedding-provider local --continue-on-error
CITERAG_AUTH_REQUIRED=false uv run uvicorn citerag.api:create_app --factory --port 8000
CITERAG_AUTH_REQUIRED=false uv run python -m citerag.eval run --config eval/config.tier1.yaml
```

`CITERAG_DATABASE_URL` (or `CITERAG_EVAL_DATABASE_URL`) overrides the eval config's
database URL, so the same config runs on the host and inside Compose.

## Evaluation harness

```bash
make eval                                   # Tier-1 gates + ablations + latency (no key needed)
make eval-baseline JUSTIFICATION="why"      # re-record the reference-machine baseline
uv run python -m citerag.eval run --config eval/config.tier1.yaml --tier2   # needs a key
```

Artifacts: `eval/results/latest.md`, `latest.json`, and a timestamped JSON per run.
The golden set is `eval/golden_set.jsonl`: 45 questions (30 dev / 15 held-out,
39 answerable / 6 unanswerable) with exact doc+span labels validated by
`scripts/validate_gold.py`. Tier-1 covers 12 ablations (6 configurations × fixed/semantic),
200 warm latency requests, p50/p95, cost per 1k queries, bootstrap CIs, and a baseline
regression check. Tier-2 runs the answer pipeline, deterministic citation metrics, and a
separate claim-level judge; without a key it reports **BLOCKED**.

## Tests and gates

```bash
make unit          # no Docker
make test          # full pytest, coverage gates (>=85% overall, >=90% core modules)
make lint type     # ruff + mypy --strict
make security      # bandit, pip-audit, gitleaks, Trivy fs, security tests
make image-scan    # Docker build + Trivy image
```

CI runs static checks, the full test suite against a pgvector service, the security
scanners, a Docker image scan, and the Tier-1 retrieval evaluation. Nightly runs Tier-1 +
Tier-2 (Tier-2 BLOCKED unless the `ANTHROPIC_API_KEY` secret exists). See
`.github/workflows/ci.yml` and `.github/workflows/nightly-eval.yml`.

| Gate | Evidence |
|---|---|
| G1 static | `ruff check`, `ruff format --check`, `mypy --strict src/` |
| G2 unit | 91.7% line coverage; core modules 95.9 / 100 / 91.5% |
| G3 functional | API happy path, ingest idempotency, toggles, abstention, error contracts |
| G4 integration | Alembic up/down/up, HNSW EXPLAIN, 10-doc × 50 parallel searches, reconnect, `/readyz` |
| G5 eval | Tier-1 thresholds + held-out hybrid vs dense comparison |
| G6 security | zero unresolved high/critical; auth/rate/size/path/injection/SQL/fuzz tests |
| G7 repro | Compose smoke locally; CI + nightly workflows committed |
| G8 docs | this README, RESULTS, SECURITY, INTERVIEW, LOOP_LOG, OpenAPI |

## Corpus and license

320 pages of the PostgreSQL 16 documentation, retrieved 2026-12-05 under the
[PostgreSQL License](data/LICENSE-POSTGRESQL.txt). URLs, retrieval dates and licenses:
[`data/SOURCES.md`](data/SOURCES.md). Code is MIT licensed.

## Limitations

- Rate limiting and the daily cost breaker are in-process, correct for the documented
  single-container deployment; a multi-replica deployment needs a shared store.
- The cross-encoder runs on CPU; p95 is ~2.5 s for top-30 reranking on the reference
  machine. The gate is 3 s, so this is the dominant cost.
- Corpus extraction is HTML/Markdown/text + PDF text layers; scanned PDFs/OCR and URL
  ingestion are out of scope.
- Tier-2 answer quality is BLOCKED until an Anthropic key is provided; no answer metrics
  are claimed.
