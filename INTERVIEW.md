# Interview walkthrough

A 10-minute tour of CiteRAG: what it does, how it works, what the evidence says, and
where the boundaries are.

## 1. What problem does this solve?

Answer questions over a trusted documentation corpus with **auditable citations**, and
measure retrieval quality independently of the generator. The hard parts are not "call an
LLM": they are correct chunk provenance, hybrid retrieval that survives exact identifiers,
citation enforcement, abstention when evidence is missing, and evaluation that cannot be
gamed by tuning on the test set.

## 2. Walk me through a request

1. `POST /answer` authenticates the key, applies the body limit and per-key token bucket.
2. The query is embedded with BGE-small and, in parallel, searched lexically (Postgres FTS
   or BM25) for 50 candidates each.
3. Dense and lexical lists are fused with RRF (k=60) or weighted min-max scores; ties
   break on chunk ID.
4. A cross-encoder reranks the top 30 and the API returns the top 5 with per-stage scores.
5. The prompt builder wraps each chunk in `<document id="...">` and asks for one citation
   marker per claim. The generator (Anthropic or a deterministic fake) answers.
6. Citation IDs are validated against the retrieved set. Invalid IDs are stripped; if any
   were invalid, the generator is retried once. With no valid citations the answer
   abstains. Uncited sentences and retry/abstention flags are returned.
7. Usage is priced, persisted to `usage_events`, and the daily cost guard is checked.

## 3. Why two chunkers, and why character offsets?

Fixed chunks (400 tokens, 15% overlap) are the predictable baseline. Semantic chunks split
at headings and paragraph boundaries with min/max token budgets, so citations carry a
coherent section path. Both write `char_start`/`char_end` into the normalized extracted
text. Gold labels use the same doc+span coordinates, so retrieval metrics are independent
of chunking. A retrieved chunk counts as a hit when it overlaps ≥50% of the gold span.
Fixed chunks also inherit the nearest preceding heading, which keeps `section_path`
useful even without semantic splitting.

## 4. Why hybrid retrieval, and why compare RRF with weighted fusion?

Dense embeddings handle paraphrase; lexical search handles exact identifiers (`pg_stat_activity`,
`CREATE INDEX CONCURRENTLY`) that embeddings blur. RRF is parameter-light and robust.
Weighted min-max fusion can exploit calibrated scores but is more sensitive to scale and
outliers. The harness evaluates both across both indices, so the claim is measured rather
than asserted. In the current dev run, hybrid RRF reaches 1.000 recall@5 on fixed and
0.962 on semantic vs 0.923 dense-only; lexical-only is weaker (0.808/0.769), confirming the
two signals are complementary rather than redundant.

## 5. Why a cross-encoder, and what does it cost?

A bi-encoder retrieves broadly but scores query and document independently. A cross-encoder
scores the pair jointly and fixes ordering errors in the top 30. The price is latency: on
the reference CPU, reranking dominates the request at p95 ≈ 2.44 s of a 2.51 s total. The
3 s p95 gate is therefore mostly a reranker budget. If latency were tighter, options are
smaller `rerank_n`, a distilled model, batching, or GPU inference — each is a measurable
tradeoff, not a guess.

## 6. How do you stop unsupported answers?

Three layers: (a) structural prompting marks documents as untrusted data; (b) citation
validation rejects unknown chunk IDs, retries once, and abstains when nothing valid
remains; (c) deterministic response metrics (`citation_validity_rate`,
`uncited_sentence_count`, `invalid_citation`, `retried`, `abstained`) are reported on every
answer. Tier-2 adds a separate claim-level judge plus a small human calibration set. The
system does not claim the judge is ground truth; it is a versioned, replaceable signal.

## 7. How is retrieval evaluated?

45 questions: 30 dev / 15 held-out, 39 answerable and 6 unanswerable, mixing definitions,
how-to, conceptual, exact-identifier, comparison and multi-hop questions. Gold labels are
document + character spans validated by `scripts/validate_gold.py`, so they do not depend
on chunk boundaries. Metrics: recall@5, evidence recall@5, MRR, nDCG@10. Small samples get
95% bootstrap CIs. Twelve ablations (six configurations × two indices) run against the same
gold set. Held-out questions are never used for tuning; the G5 comparison is reported
separately.

## 8. Your reranker lowers dev recall on the fixed index. Why keep it?

Honest answer: reranking is not free. On fixed chunks, hybrid RRF without rerank scores
1.000 dev recall@5; adding the reranker gives 0.962 because one gold span is pushed just
below rank 5. On held-out, hybrid+rerank is 1.000 vs dense 0.923. MRR on dev also dips
slightly (0.881 → 0.828) while semantic MRR improves (0.840 → 0.888). The reranker is
optimizing pairwise relevance, not our span-overlap recall, and the sample is small
(30 dev questions), so CIs overlap. The harness reports this instead of hiding it; a next
step would be a larger held-out set or a reranker trained/calibrated for this task, not
tuning the gate until it passes.

## 9. What are the security controls?

Hashed API keys with constant-time comparison; per-key token buckets; body/upload limits;
filename sanitization; no URL ingestion (no SSRF); parameterized SQL with a source-grep
regression test; prompt-injection delimiting plus sentinel/secret scrubbing; citation
validation with retry/abstention; a daily USD circuit breaker; non-root read-only container
with `no-new-privileges`; and bandit/pip-audit/gitleaks/Trivy in CI. The known limitation is
that rate limits and spend accounting are in-process — correct for one container, not for a
fleet. That is documented rather than hand-waved.

## 10. What breaks first at scale, and what would you do next?

The reranker's CPU latency and the in-process limiter. Next steps, in order: move rate
limits and spend accounting to Redis/Postgres with atomic counters; batch or GPU-serve the
cross-encoder; add a retrieval cache keyed by normalized query; evaluate a distilled
reranker; grow the held-out set and add per-type confidence intervals; and run Tier-2
nightly once an Anthropic key is available. Migration and ingestion are already idempotent,
and `/readyz` reports dependency health, so horizontal API replicas are mostly a state-store
problem rather than an application rewrite.

## Numbers to quote (from `docs/RESULTS.md`)

- 320 documents, 1,869 fixed + 2,338 semantic chunks, 384-d embeddings, HNSW cosine.
- Dev: fixed hybrid+rerank recall@5 0.962 / MRR 0.828; semantic 1.000 / 0.888.
- Held-out: hybrid+rerank recall@5 1.000 on both vs 0.923 dense-only.
- p95 2,512 ms over 200 warm requests; rerank stage p95 2,445 ms.
- Retrieval cost per 1,000 queries: $0.0000 with local embeddings.
- Tier-2: BLOCKED without `ANTHROPIC_API_KEY`; no answer-quality numbers claimed.
