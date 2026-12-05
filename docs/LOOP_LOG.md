# Loop log

Build loop for CiteRAG. Each iteration names the roles involved, the slice delivered, the
checks run, and a one-screen gate dashboard. Hard cap: 25 iterations; this run closed in 8.
"PASS" means the evidence was produced in this repository; "BLOCKED" means an external
dependency is missing; "NOT RUN" means the gate had no implementation yet.

## Iteration 1 — Skeleton, decisions, contracts

**Roles:** Tech Lead/Architect, QA, DevOps  
**Slice (M0):** `docs/PLAN.md` with architecture, ER model, API contract, ADR-001..011,
risks, DoD; typed `Settings`; app factory/DI protocols; pytest/ruff/mypy/coverage config;
`.env.example`, ignore files, pre-commit scaffold.

**Checks:** project imported, settings tests collected; no end-to-end gate yet.

**Dashboard**

| G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 |
|---|---|---|---|---|---|---|---|
| NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

## Iteration 2 — Schema, extraction, idempotent ingestion

**Roles:** Backend, QA  
**Slice (M1):** Alembic `0001_initial` (documents, chunks, ingest_state, usage_events,
pgvector HNSW, GIN tsvector, generated `tsv`); HTML/Markdown/text/PDF extraction with
normalized text; content-hash dedupe, changed-document delete/rebuild, manifest-driven CLI,
UTF-8-safe offsets.

**Checks:** migrations applied on pgvector; ingest round-trip and idempotency tests;
extraction/offset unit tests.

**Dashboard**

| G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 |
|---|---|---|---|---|---|---|---|
| NOT RUN | PARTIAL | NOT RUN | PARTIAL | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

## Iteration 3 — Chunking, hybrid retrieval, reranking

**Roles:** Search/ML, Backend, QA  
**Slice (M2–M4):** fixed (400 tokens/15% overlap) and semantic (heading/paragraph,
100–400 tokens) chunkers with exact offsets and heading paths; local BGE-small + hosted +
fake embedding providers; dense pgvector and Postgres FTS/BM25 lexical retrieval; RRF k=60
and weighted fusion with deterministic tie-breaks; cross-encoder top-30→top-5 on a
threadpool; stage toggles and per-stage scores in `/search`.

**Checks:** chunk boundary/offset tests; HNSW `EXPLAIN`; 10-document × 50 parallel hybrid
searches; BM25 vs FTS parity; stage-toggle tests; reranker ordering tests.

**Dashboard**

| G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 |
|---|---|---|---|---|---|---|---|
| PARTIAL | PARTIAL | PARTIAL | PARTIAL | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

## Iteration 4 — Answer path and citation enforcement

**Roles:** Search/ML, Backend, Security, QA  
**Slice (M5):** `/answer` with prompt builder that delimits untrusted documents; Anthropic
generator behind an interface plus deterministic `FakeGenerator`; citation validation,
strip-invalid + retry-once, abstention; deterministic response metrics
(`citation_validity_rate`, `uncited_sentence_count`, retry/abstain flags); API-key auth,
per-key token buckets, body/upload limits, uniform error envelope, `/healthz`, `/readyz`,
`/metrics`.

**Checks:** API round-trip; invalid-citation retry; abstention; auth/rate/size tests;
prompt-injection and secret/sentinel scrubbing; SQL interpolation grep; no-URL-fetch test.

**Dashboard**

| G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 |
|---|---|---|---|---|---|---|---|
| PARTIAL | PARTIAL | PASS | PARTIAL | NOT RUN | PARTIAL | NOT RUN | NOT RUN |

## Iteration 5 — Corpus, golden set, evaluation harness

**Roles:** Eval, Search/ML, Tech Writer  
**Slice (M6):** 320-page PostgreSQL 16 corpus (PostgreSQL License, `SOURCES.md`);
45-question golden set (30 dev / 15 held-out, 39 answerable / 6 unanswerable) with
span-validated labels; eval runner with 6 ablations × fixed/semantic, bootstrap CIs,
200 warm latency requests, cost/1k, gates, baseline comparison, Tier-1/Tier-2 separation;
JSON + Markdown reports.

**Checks:** label quote exactness test; first full real-model Tier-1 run (817.9 s):
fixed recall@5 0.962 / MRR 0.828, semantic 1.000 / 0.888, p95 2,512 ms — all gates pass.
Held-out: hybrid+rerank 1.000 vs dense 0.923 on both indices. Tier-2 reports BLOCKED
(no Anthropic key), not fake numbers.

**Dashboard**

| G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 |
|---|---|---|---|---|---|---|---|
| PASS | PASS | PASS | PASS | PASS | PARTIAL | NOT RUN | PARTIAL |

## Iteration 6 — Security hardening and scans

**Roles:** Security, QA, Backend  
**Slice (M7):** threat model in `SECURITY.md`; deterministic fuzz corpus for `/search`;
path traversal and NUL-byte guards; migration up/down/up test; scanner configuration
(`.gitleaks.toml`, pip-audit export excluding the editable project).

**Checks:** bandit clean; pip-audit no known vulnerabilities; gitleaks no leaks; Trivy fs
0 high/critical; security suite green; fuzz queries never 500.

**Dashboard**

| G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 |
|---|---|---|---|---|---|---|---|
| PASS | PASS | PASS | PASS | PASS | PASS | PARTIAL | PARTIAL |

## Iteration 7 — CI, image, reproducibility

**Roles:** DevOps, QA, Tech Lead  
**Slice (M8):** `ci.yml` (static, full tests with pgvector service, security scans, Docker
build + image scan, Tier-1 eval) and `nightly-eval.yml` (Tier-1 + Tier-2, key-gated);
`.python-version`; Makefile security fixes; eval DB URL override for host vs Compose;
OpenAPI export; coverage gate 91.7% overall (core 95.9/100/91.5).

**Checks:** Docker build; Trivy image scan; Compose smoke (`/healthz`, `/readyz`,
`/search`); full test suite 135 passed; ruff/mypy clean.

**Dashboard**

| G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 |
|---|---|---|---|---|---|---|---|
| PASS | PASS | PASS | PASS | PASS | PASS | PASS (local) | PARTIAL |

## Iteration 8 — Final gate run, docs, sign-off

**Roles:** Tech Lead/Architect, QA, Eval, Security, Tech Writer  
**Slice:** final Tier-1 run with baseline verification; RESULTS, README, SECURITY,
INTERVIEW; this log; final dashboard.

**Checks:** final Tier-1 rerun (869.9 s) — all 5 gates PASS, baseline **pass**, p95
2,518.4 ms; held-out hybrid+rerank 1.000 vs dense 0.923 on both indices. Full suite 135
passed, 91.7% overall; ruff check/format and mypy --strict clean; bandit, pip-audit,
gitleaks and Trivy filesystem scans clean.

**Final dashboard**

| Gate | Status | Evidence |
|---|---|---|
| G1 static | **PASS** | ruff check/format clean; mypy --strict 25 files |
| G2 unit | **PASS** | 135 tests; 91.7% overall; core 95.9 / 100 / 91.5% |
| G3 functional | **PASS** | API round-trip, idempotency, toggles, abstention, errors, limits |
| G4 integration | **PASS** | migrations up/down/up; HNSW EXPLAIN; 10 docs × 50 parallel; reconnect; `/readyz` |
| G5 eval | **PASS** | Tier-1 gates + baseline pass; held-out hybrid 1.000 vs dense 0.923 |
| G6 security | **PASS** | scanners 0 high/critical; auth/rate/size/path/injection/SQL/fuzz |
| G7 repro | **PASS (local)** | Compose smoke + Make targets verified; CI/nightly committed; remote CI not executed here |
| G8 docs | **PASS** | README, RESULTS, SECURITY, INTERVIEW, LOOP_LOG, OpenAPI |
| Tier-2 answers | **BLOCKED** | no `ANTHROPIC_API_KEY`; harness reports blocked, no metrics invented |

**Sign-off (Tech Lead):** Tier-1 is green on the reference machine and reproducible via the
committed workflows. The only unresolved item is Tier-2 answer quality, blocked on a
credential; it is not reported as a pass. No held-out tuning was performed.
