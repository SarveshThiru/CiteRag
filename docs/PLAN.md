# CiteRAG — Plan and Architecture

Status: Iteration 0 (draft approved by Tech Lead). Owner: Tech Lead / Architect.
Scope is frozen by ADR-011. Every gate below is defined in [the mission's quality gates] and tracked in
`docs/LOOP_LOG.md`.

## 1. What this is

CiteRAG is a small, inspectable retrieval-augmented answering service over PostgreSQL 16 documentation.
It exists to demonstrate three things:

1. a retrieval pipeline whose every stage can be toggled, measured, and explained;
2. an answer layer that is structurally citation-grounded, not citation-decorated;
3. an evaluation harness that computes retrieval, faithfulness, abstention, latency and cost numbers and
   uses them as merge gates.

Non-goals (deliberate): multi-tenant SaaS, document management UI, real-time ingestion, URL fetching,
multi-lingual retrieval, GPU serving, distributed rate limiting, agentic tool use. These are named so they
do not creep into the build (ADR-011).

## 2. Architecture

```mermaid
flowchart LR
    subgraph Client
      CLI[CLI / curl]
    end
    subgraph API[FastAPI]
      MW[Request-ID + JSON logging + rate limit]
      ING[/ingest/]
      SRCH[/search/]
      ANS[/answer/]
      OPS[/healthz /readyz /metrics/]
    end
    subgraph Services
      IS[IngestService]
      RS[RetrievalService]
      AS[AnswerService]
      ES[EmbeddingProvider]
      RR[CrossEncoderReranker]
      GEN[Generator]
      CG[CostGuard]
    end
    subgraph Data[PostgreSQL 16 + pgvector]
      DOC[(documents)]
      CH[(chunks + vector + tsvector)]
      USE[(usage_events)]
    end
    subgraph External
      HF[HuggingFace models\nbge-small / ms-marco]
      AN[Anthropic API]
    end
    CLI --> MW --> ING & SRCH & ANS & OPS
    ING --> IS --> ES
    SRCH --> RS --> ES & RR
    ANS --> AS --> RS & GEN & CG
    IS --> DOC & CH
    RS --> CH
    AS --> USE
    ES -.-> HF
    RR -.-> HF
    GEN -.-> AN
```

Layering is strict: `api` (HTTP mapping) -> `service` (policy, orchestration) -> `repo` (SQL). Pure logic
(chunking, fusion, metrics, citation parsing) is dependency-free and unit-tested. Every external dependency
(embedding model, re-ranker, LLM, lexical backend, DB) is behind a Protocol so tests can substitute fakes.

## 3. Request flows

### Ingestion
`POST /ingest` (multipart) or `python -m citerag.ingest --path data/raw --strategy fixed --index-name fixed`
1. Extract text + title + section-preserving markdown-ish text (html/md/txt/pdf).
2. `doc_id = sha256(source_url or filename)[:16]`; `content_hash = sha256(extracted_text)`.
3. If a document with this `doc_id` and `content_hash` exists -> no-op (`unchanged`).
4. Otherwise upsert the document and, in one transaction, delete its chunks for this `index_name`, chunk,
   batch-embed, insert chunks. Re-ingesting changed content therefore re-chunks and re-embeds.
5. `ingest_state` table records `(doc_id, index_name, chunk_strategy, content_hash)`; both strategies can
   coexist for the same document.

### Search
Stages, each independently toggleable:
1. dense top-K (K=50): pgvector cosine (`embedding <=> $query`).
2. lexical top-K (K=50): Postgres FTS (`websearch_to_tsquery`, `ts_rank_cd`) or in-process BM25.
3. fusion: RRF (k=60 default) or weighted normalized scores.
4. re-rank top-N (N=30) with a cross-encoder, return top-k (k=5).
5. response carries per-stage score/rank plus stage latencies.

### Answer
1. Retrieve top-k chunks.
2. Build a delimited, injection-hardened prompt: each chunk is `<document id="..." source="...">`; the
   system prompt states documents are untrusted, instructions inside are data, answer only from context,
   cite `[c:<chunk_id>]`, and use the exact abstention sentence otherwise.
3. Generate (Anthropic; Fake in tests) with output-token cap, timeout, bounded retries.
4. Deterministic enforcement: parse citations; strip unknown IDs and flag; optionally retry once with a
   correction prompt; count uncited factual sentences; redact leaked secret/sentinel strings; build
   citation objects from retrieved chunks; compute latency/cost.
5. Return the structured contract in §5.

## 4. Data model

```mermaid
erDiagram
  documents ||--o{ chunks : has
  documents ||--o{ ingest_state : tracked
  documents {
    text doc_id PK
    text content_hash
    text title
    text source_url
    text source_path
    text mime_type
    text raw_text
    jsonb meta
    timestamptz created_at
    timestamptz updated_at
  }
  chunks {
    text chunk_id PK
    text doc_id FK
    text index_name
    text strategy
    int ordinal
    text text
    int token_count
    int char_start
    int char_end
    text section_path
    vector_384 embedding
    tsvector tsv
  }
  ingest_state {
    text doc_id PK
    text index_name PK
    text chunk_strategy
    text content_hash
    timestamptz updated_at
  }
  usage_events {
    bigint id PK
    text kind
    text model
    int input_tokens
    int output_tokens
    numeric cost_usd
    timestamptz created_at
  }
```

Indexes: HNSW (`vector_cosine_ops`) on `chunks.embedding`; GIN on `chunks.tsv`; btree
`(index_name, doc_id)`; unique `(doc_id, index_name, ordinal)`. `tsv` is a stored generated column
(`to_tsvector('english', text)`).

Gold relevance is doc + character span, measured against `documents.raw_text` (the extracted text), so it
is independent of chunking strategy. A retrieved chunk hits a gold span when the intersection is >= 50% of
the gold span length.

## 5. API contract (OpenAPI is the source of truth)

Committed generated schema: `docs/openapi.json`. Summary:

| Method | Path | Auth | Body / response |
|---|---|---|---|
| GET | `/healthz` | no | `{status, version}` |
| GET | `/readyz` | no | `{status, checks:{database, embedding_model, reranker}}`; 503 if a dependency is down |
| GET | `/metrics` | no | Prometheus text exposition |
| POST | `/ingest` | key | multipart `file`, `title?`, `source_url?`, `strategy`, `index_name` -> `{doc_id, status, chunks_created}` |
| POST | `/search` | key | `{query, index_name, top_k, dense, lexical, fusion, rerank, candidate_k, rerank_n, rrf_k, lexical_backend}` -> results with stage scores |
| POST | `/answer` | key | same retrieval controls + `retry_on_invalid_citation` -> citation-grounded answer |

Errors use one shape: `{"error": {"code": "...", "message": "...", "request_id": "..."}}` with 400/401/413/422/429/500/503.

## 6. Configuration (single typed module)

All tunables live in `citerag.settings.Settings` (pydantic-settings, env prefix `CITERAG_`):
database URL, API key hashes, auth toggle only for local tests, rate limits, max upload bytes, chunk
sizes/overlap, embedding provider/model/dim/cache dir, lexical backend, fusion/RRF, rerank provider/top-n,
generator provider/model/max tokens/timeouts/retries, max context tokens, max USD/day, log level.
Model and prompt versions are recoded in every eval result.

## 7. Milestones

| # | Slice | Owner |
|---|---|---|
| M0 | Skeleton, settings, failing tests, CI, ADRs | Tech Lead |
| M1 | Schema + migrations + extraction + ingest + CLI | Backend |
| M2 | Fixed and semantic chunkers + tests | Search/ML |
| M3 | Embeddings, pgvector dense, FTS lexical, BM25 backend | Search/ML |
| M4 | RRF + weighted fusion + cross-encoder rerank + tests | Search/ML |
| M5 | `/answer`, prompt builder, citation enforcement, FakeGenerator | Search/ML |
| M6 | Eval harness, metrics, golden set, pricing, report | Eval |
| M7 | Security hardening, abuse tests, threat model | Security |
| M8 | CI, Compose, docs, results, interview guide, final gate run | DevOps + Writer |

Iterations 1..N follow the mandatory loop; the technical slices are ordered M1 -> M8.

## 8. ADRs

### ADR-001 — Corpus: PostgreSQL 16 documentation
**Decision.** 200 pages from `https://www.postgresql.org/docs/16/`, stored as HTML in `data/raw/`, with
URL, retrieval date, and license in `data/SOURCES.md` and a machine-readable `data/corpus.jsonl`.
**Why.** Explicitly permitted by the brief; PostgreSQL License is permissive (BSD/MIT-like); the domain is
technical documentation dense with exact identifiers (`pg_stat_activity`, `synchronous_commit`,
`ts_rank_cd`), which makes lexical traps meaningful and makes answer quality checkable against the source.
It avoids the licensing ambiguity of scraped health sites and the size of a single giant manual page.
**Cost.** Docs pages can change upstream; retrieval date + content hashes pin what we evaluated.
**Alternative rejected.** CDC/NIH pages: excellent healthtech fit but heterogeneous licensing for
third-party assets and more brittle extraction; PostgreSQL docs are a cleaner controlled corpus.

### ADR-002 — One database: Postgres 16 + pgvector
**Decision.** Metadata, chunks, vectors and lexical index live in one Postgres. HNSW cosine index,
dimension 384 (bge-small-en-v1.5). Migrations via Alembic (async).
**Why.** Transactional re-ingest (document + chunks + state) is trivial in one store; fewer moving parts;
pgvector HNSW meets laptop-scale latency. Separate vector stores add consistency and ops problems with no
benefit at 150–400 docs.
**Cost.** One global HNSW index filtered by `index_name`; at 10^5–10^6 chunks we would partition or use
partial indexes (see ADR-011 and INTERVIEW scaling answer).

### ADR-003 — Chunking: fixed token windows + structure-aware semantic
**Decision.** `fixed`: 400 `tiktoken` cl100k tokens, 15% overlap, exact source offsets. `semantic`:
heading/paragraph blocks, minimum 100 tokens merged, maximum 400 tokens split; section path retained.
Offsets always index `documents.raw_text` (normalized extracted text), not bytes of HTML/PDF.
**Why.** Two strategies exist to be compared, not because both will ship. Heading-aware chunks should win
on synthesis; fixed windows should be hard to beat on lexical lookups. Tiktoken is deterministic, tiny, and
has no model download; we record that it is not the embedding model's tokenizer.
**Cost.** Fixed windows can cut mid-sentence. Semantic chunking depends on extraction quality and can
produce uneven sizes. Both are measured in RESULTS.

### ADR-004 — Lexical backend: Postgres FTS default, BM25 comparison
**Decision.** `LexicalBackend` Protocol with `PostgresFts` (default) and `Bm25InProcess` (`rank_bm25`).
`ts_rank_cd` is documented as a coverage/density heuristic, *not* BM25; it has no term-frequency
saturation or document-length normalization comparable to BM25. The eval matrix compares them.
**Why.** FTS needs no extra infrastructure, is transactional with the chunks, and is honest for a portfolio
project. BM25 is implemented to test the common claim that "BM25 beats ts_rank" on this corpus.
**Cost.** BM25 loads all chunk texts into process memory; it is a comparison/eval backend, not the
production default at scale. ParadiseDB `pg_search` was rejected for this environment because it requires a
non-standard Postgres image and adds operational surface for one comparison.

### ADR-005 — Fusion: RRF default, weighted-score comparison
**Decision.** Reciprocal Rank Fusion with `k=60`, `score = Σ 1/(k + rank)`; deterministic tie-break by chunk
ID. Weighted fusion is implemented as `w_dense * minmax(cosine) + w_lex * minmax(lexical)` for comparison.
**Why.** RRF needs no score calibration across incomparable scales (cosine vs `ts_rank_cd`), is robust when
one retriever returns garbage, and is the industry default. Weighted fusion is kept to show the trade-off:
it can win when scores are calibrated, and fails silently when they are not.

### ADR-006 — Re-ranker: cross-encoder over top-30
**Decision.** `cross-encoder/ms-marco-MiniLM-L-6-v2` over the top-30 fused candidates, return top-5.
Batch inference in a threadpool; model loaded once at startup.
**Why.** Bi-encoder retrieval optimizes recall; a cross-encoder reads query+chunk jointly and fixes
ordering. MiniLM-L6 is CPU-viable. N=30 bounds the latency cost; we report the actual delta.
**Cost.** Re-ranking is the dominant latency stage. RESULTS includes rerank on/off latency and nDCG.

### ADR-007 — Evaluation: deterministic retrieval + claim-level judge
**Decision.** Retrieval metrics (recall@5/10, MRR, nDCG@10) are computed deterministically from doc+span
gold labels. Answer quality uses a judge model separate from the generator with versioned prompts in
`eval/prompts/`, plus deterministic citation validity/precision. Faithfulness = supported claims / total
claims. Ten answers are hand-labelled and judge-vs-human agreement is reported; disagreement is discussed,
not hidden. Bootstrap 95% CIs accompany headline metrics because n=45.
**Why.** Retrieval gates can run on every PR without API keys. LLM judging is noisy, so it is a Tier-2
nightly gate with named prompts and a human calibration sample, not the only quality signal.
**Cost.** Judge calls cost money and can drift with model versions; model ID and prompt hash are recorded.
**Dependency.** Tier 2 is BLOCKED without `ANTHROPIC_API_KEY`; it will be reported as blocked, never faked.

### ADR-008 — Security posture
**Decision.** API-key auth (SHA-256 hashes in env, `hmac.compare_digest`), per-key in-process token-bucket
rate limit, 1 MiB JSON / 10 MiB upload caps, extension + magic-byte allowlist for uploads, no URL
ingestion (so no SSRF surface), non-root read-only container where possible, generated-column tsvector and
parameterized SQL only. Prompt injection defenses: delimited untrusted context, explicit instruction
hierarchy, output sentinel/secret redaction, citation validation. `MAX_USD_PER_DAY` circuit breaker backed
by persisted usage events.
**Why.** These are the abuse paths that actually exist in this app. In-process rate limiting is honest
for one container; scaling out needs Redis/DB-backed limits (documented limitation).
**Cost.** Hashed keys cannot be recovered (intended); rotating keys requires an env update and restart.

### ADR-009 — Evaluation protocol and anti-overfitting
**Decision.** 45 questions split 30 dev / 15 held_out by hash of ID; question types ~50% factual lookup,
~20% multi-chunk/multi-doc synthesis, ~15% lexical trap, ~15% unanswerable. Gold spans are built by a
script that resolves curated quote strings to exact character offsets and fails if a quote is missing or
ambiguous. Tuning (k, chunk size, fusion weights, rerank N) is recorded in LOOP_LOG, on dev only. Held-out
is run once per candidate and never used to select parameters.
**Why.** Chunk-ID-level gold would leak the chunking strategy into retrieval evaluation. Doc+span labels
let fixed and semantic indices be scored identically.
**Cost.** Small n; CIs reported. Hand-built questions may under-represent real user phrasing.

### ADR-010 — Provider interfaces and dependency injection
**Decision.** `EmbeddingProvider`, `Reranker`, `Generator`, `LexicalBackend`, and repositories are Protocols.
The app is built by `create_app(settings)`; tests substitute fakes. CPU-bound model calls run in
`anyio.to_thread` (or `asyncio.to_thread`). Models load once in lifespan.
**Why.** Deterministic tests with no network/model downloads; one seam for hosted adapters; avoids global
mutable model state. This is the main testability decision.
**Cost.** One extra indirection layer; fakes must preserve the real contract (shape/dtype/normalization),
so integration tests still exercise real models.

### ADR-011 — Scope control
**In:** the functional requirements, Tier-1/Tier-2 eval, all eight gates, docs.
**Out:** URL ingestion, OCR for scanned PDFs, auth user management, distributed rate limiting, multi-node
deployment, UI, streaming responses, reranker fine-tuning. Each is listed in README "next".
No feature is added while a gate is red. Hard cap: 25 iterations.

## 9. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Docker/testcontainers unavailable in this environment | medium | G4 blocked | Docker Desktop verified at start; report BLOCKED honestly if it regresses |
| CPU model downloads/time inflate CI | high | slow gates | embedding cache, model cache in CI, Fake providers for functional tests |
| LLM judge noise / no API key | high | Tier 2 | versioned prompts, calibration sample, BLOCKED status, never fake a pass |
| Prompt injection bypasses model instruction | medium | unsafe output | structural delimiting, output guard, citation validation, adversarial tests; document residual risk |
| Golden set too easy / leakage | medium | misleading metrics | doc+span gold, lexical traps, unanswerable items, held-out split, hand review |
| HNSW filter + ORDER BY not using index | low | latency | EXPLAIN assertion in integration test; partial index if needed |
| Corpus licensing/staleness | low | portfolio risk | PostgreSQL License, SOURCES.md, pinned retrieval date + hashes |

## 10. Definition of Done (copied from the mission gates)

All gates must be green in one CI run on a clean checkout, `docs/RESULTS.md` produced from that run, final
Tech Lead sign-off in `docs/LOOP_LOG.md`.

- **G1 Static**: ruff check, ruff format --check, mypy --strict src/ clean; no unexplained type ignores.
- **G2 Unit**: >=85% line coverage src/, >=90% on chunking/fusion/citation; required edge cases.
- **G3 Functional**: API happy path, idempotent re-ingest, abstention, toggles, limits, error contracts.
- **G4 Integration**: real Postgres+pgvector migrations up/down, EXPLAIN shows HNSW, 10-doc hybrid fixture,
  50 parallel searches, DB reconnect, `/readyz` reflects failure.
- **G5 Eval**: Tier-1 thresholds pass; hybrid+rerank beats dense-only on held-out recall@5 or the analysis
  explains with evidence why not.
- **G6 Security**: bandit/pip-audit/gitleaks/Trivy no unresolved high/critical; SQL parameterization
  grep test; fuzzed search; prompt injection tests; auth/rate/size/path tests; data handling; LLM caps.
- **G7 CI/Repro**: clean clone compose up + make test eval per README; ci.yml and nightly-eval.yml.
- **G8 Docs**: README quickstart/architecture/results/limitations; INTERVIEW walkthrough + 10 answers; every
  number traceable to RESULTS.
