# Results

All numbers below come from `eval/results/latest.json` / `latest.md` produced by the run
recorded here. Nothing is hand-entered unless stated.

- **Run timestamp:** 2026-12-05T08:00:47Z (final verification run; the first run at
  07:13:04Z produced identical retrieval metrics, so only one set is shown).
- **Environment:** CPU-only Windows development machine, Python 3.12.14, Postgres 16 +
  pgvector (`pgvector/pgvector:pg16`), local `BAAI/bge-small-en-v1.5` (384d), local
  `cross-encoder/ms-marco-MiniLM-L-6-v2`.
- **Command:** `uv run python -m citerag.eval run --config eval/config.tier1.yaml`
- **Elapsed:** 869.9 s (includes both indices × 6 ablations, 156 rerank calls, and the
  latency pool).

## Corpus and indices

| Item | Value |
|---|---|
| Documents | 320 (PostgreSQL 16 docs, PostgreSQL License, retrieved 2026-12-05) |
| Raw files | 365 (45 short/navigation pages skipped before manifest) |
| Fixed chunks | 1,869 (400 cl100k tokens, 15% overlap) |
| Semantic chunks | 2,338 (heading/paragraph, 100–400 tokens) |
| Embedding | BGE-small-en-v1.5, 384 dimensions, normalized |
| Dense index | pgvector HNSW, cosine (`vector_cosine_ops`) |
| Lexical | Postgres FTS (`tsvector` GIN) default; BM25 backend available |

## Golden set

45 questions, 30 dev / 15 held-out, 39 answerable / 6 unanswerable. Types: conceptual 13,
exact identifier 11, definition 9, how-to 4, comparison 1, multi-hop 1, unanswerable 6.
Gold labels are document ID + character span into the extracted text, validated for exact
quote equality by `scripts/validate_gold.py`. Retrieval metrics use only answerable
questions (26 dev, 13 held-out).

## Retrieval ablations — dev split (mean, 95% bootstrap CI)

| Index | Ablation | Recall@5 | Evidence recall@5 | MRR | nDCG@10 |
|---|---|---|---|---|---|
| fixed | dense | 0.923 [0.808, 1.000] | 0.923 | 0.678 [0.535, 0.804] | 0.698 |
| fixed | lexical | 0.808 [0.654, 0.962] | 0.808 | 0.738 [0.565, 0.892] | 0.720 |
| fixed | hybrid_rrf | 1.000 [1.000, 1.000] | 1.000 | 0.881 [0.779, 0.971] | 0.869 |
| fixed | hybrid_weighted | 1.000 [1.000, 1.000] | 1.000 | 0.885 [0.782, 0.974] | 0.872 |
| fixed | hybrid_rrf_rerank | 0.962 [0.885, 1.000] | 0.962 | 0.828 [0.708, 0.936] | 0.817 |
| fixed | hybrid_weighted_rerank | 0.962 [0.885, 1.000] | 0.962 | 0.828 [0.708, 0.936] | 0.817 |
| semantic | dense | 0.923 [0.808, 1.000] | 0.923 | 0.705 [0.564, 0.833] | 0.711 |
| semantic | lexical | 0.769 [0.577, 0.923] | 0.769 | 0.712 [0.538, 0.875] | 0.689 |
| semantic | hybrid_rrf | 0.962 [0.885, 1.000] | 0.962 | 0.840 [0.712, 0.952] | 0.825 |
| semantic | hybrid_weighted | 0.962 [0.885, 1.000] | 0.962 | 0.862 [0.737, 0.971] | 0.842 |
| semantic | hybrid_rrf_rerank | 1.000 [1.000, 1.000] | 0.981 | 0.888 [0.785, 0.962] | 0.864 |
| semantic | hybrid_weighted_rerank | 1.000 [1.000, 1.000] | 0.981 | 0.888 [0.785, 0.962] | 0.864 |

## Held-out split (never tuned; G5 comparison)

| Index | Dense recall@5 | Hybrid+rerank recall@5 | Dense MRR | Hybrid+rerank MRR |
|---|---|---|---|---|
| fixed | 0.923 | **1.000** | 0.769 | 0.810 |
| semantic | 0.923 | **1.000** | 0.731 | 0.865 |

Hybrid+rerank beats dense-only on held-out recall@5 for both chunkings. The held-out
split has 13 answerable questions, so these are coarse measurements; the bootstrap CIs on
dev overlap between many configurations.

## Latency (200 warm requests, semantic index, rerank top-30)

| Metric | Value |
|---|---|
| p50 | 2,017.2 ms |
| p95 | 2,518.4 ms |
| mean | 2,035.5 ms |
| Stage p95 — embed | 60.3 ms |
| Stage p95 — dense | 79.9 ms |
| Stage p95 — lexical | 8.1 ms |
| Stage p95 — fusion | 0.4 ms |
| Stage p95 — rerank | **2,443.1 ms** |
| Stage p95 — total | 2,518.4 ms |

Reranking is ~97% of tail latency; the p95 gate is effectively a CPU reranker budget.

## Cost

Retrieval cost per 1,000 queries: **$0.0000** with local embeddings (priced from
`eval/pricing.yaml`; query prefix included). Generation cost is excluded from Tier-1 and
is only measured in Tier-2, which is blocked here.

## Gates

| Gate | Value | Threshold | Status |
|---|---|---|---|
| fixed:recall_at_5 | 0.9615 | 0.7500 | **PASS** |
| fixed:mrr | 0.8282 | 0.5500 | **PASS** |
| semantic:recall_at_5 | 1.0000 | 0.7500 | **PASS** |
| semantic:mrr | 0.8878 | 0.5500 | **PASS** |
| p95_ms | 2,518.45 | 3,000.00 | **PASS** |

Baseline comparison on the final reference-machine run is **pass** (`latest.md`): retrieval
deltas are 0.0000 and p95 is +6.7 ms against the recorded baseline. CI uses
`--no-baseline` because p95 is machine-dependent. The baseline is recorded in
`eval/baseline.json` with a justification and is compared with tolerances of 0.02 for
recall/MRR and +20% (+100 ms) for p95.

## Tier-2 answer quality

**BLOCKED.** Neither `ANTHROPIC_API_KEY` nor `CITERAG_ANTHROPIC_API_KEY` is set in this
environment, so no answers were generated and no answer-quality metric is reported. The
runner records `tier2.status = "blocked"`; it does not fabricate a pass. Nightly CI runs
Tier-2 automatically when the repository secret exists. The harness computes abstention
recall, false-abstention rate, citation validity, uncited sentences, claim-support rate,
generation/judge latency and cost, and checks for at least 10 human-labelled answers in
`eval/judge_calibration.jsonl` for judge calibration. That calibration is also **not
performed** here because it requires generated answers; no calibration claim is made.

## Interpretation

1. **Hybrid retrieval is the win.** Dense-only and lexical-only each miss questions the
   other finds; RRF/weighted fusion reaches or approaches 1.000 dev recall@5 on both
   chunkings. Exact-identifier questions are the clearest lexical contribution.
2. **Semantic chunking helps the reranked system.** Semantic hybrid+rerank reaches 1.000
   dev recall@5 and 0.888 MRR; fixed reaches 0.962 and 0.828. Chunks aligned to headings
   give the cross-encoder cleaner evidence.
3. **The reranker is a tradeoff, not a free win.** On fixed chunks, reranking drops dev
   recall from 1.000 to 0.962 (one gold span falls below rank 5) and MRR from 0.881 to
   0.828, while held-out recall rises to 1.000 vs 0.923 dense-only. With 30 dev questions
   these differences are inside overlapping CIs. The honest read: reranking improves
   held-out ordering on this set but can hurt top-5 span overlap on small samples.
4. **RRF and weighted fusion are indistinguishable here.** The weighted variant is
   marginally higher on dev MRR (0.885 vs 0.881 fixed; 0.862 vs 0.840 semantic) and
   identical after reranking. RRF stays the default because it needs no score calibration.
5. **Latency is dominated by the reranker**, leaving ~0.5 s of p95 headroom. Larger
   `rerank_n`, a bigger model, or concurrent load would breach the gate.

## Threats to validity

- 30 dev / 13 answerable held-out questions: small. CIs are wide and overlap; do not
  over-read 0.96 vs 1.00.
- Recall uses ≥50% span overlap, a proxy for "the evidence is in the chunk", not an
  answer-correctness metric.
- One corpus and one embedding/reranker pair; no cross-corpus generalization claim.
- One latency run on one CPU; p95 is machine- and load-dependent. CI skips the
  reference-machine baseline for this reason.
- Tier-1 uses the deterministic fake generator. No claim is made about answer fluency or
  factual correctness; that is Tier-2, which is blocked.

## Reproduction

```bash
docker compose up -d db
uv sync --all-groups
uv run alembic upgrade head
uv run python -m citerag.ingest --path data/raw --manifest data/corpus.jsonl \
  --strategy fixed --index-name fixed --embedding-provider local --continue-on-error
uv run python -m citerag.ingest --path data/raw --manifest data/corpus.jsonl \
  --strategy semantic --index-name semantic --embedding-provider local --continue-on-error
uv run python -m citerag.eval run --config eval/config.tier1.yaml
```

## Gate evidence (project-wide)

| Gate | Evidence |
|---|---|
| G1 static | `ruff check .`, `ruff format --check .`, `mypy --strict src/` (25 files) |
| G2 unit | 135 tests; 91.7% overall; chunking 95.9%, fusion 100%, citations 91.5% |
| G3 functional | API round-trip, idempotent/changed ingest, toggles, abstention, errors, limits |
| G4 integration | Alembic upgrade/downgrade/upgrade; HNSW EXPLAIN; 10 docs × 50 parallel; reconnect; `/readyz` 503 |
| G5 eval | gates above; held-out comparison above; baseline check on reference run |
| G6 security | bandit/pip-audit/gitleaks/Trivy clean; auth/rate/size/path/injection/SQL/fuzz tests |
| G7 repro | Compose + Make targets verified locally; CI/nightly workflows committed; remote CI not run here |
| G8 docs | README, this file, SECURITY, INTERVIEW, LOOP_LOG, OpenAPI |
