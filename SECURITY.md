# Security

## Reporting

This is a portfolio project and not a hosted service. If you find a vulnerability,
open a private security advisory or contact the maintainer directly rather than filing a
public issue. Please include reproduction steps and the affected commit.

## Scope and assets

In scope: the HTTP API (`/ingest`, `/search`, `/answer`), the retrieval/ingestion
pipeline, the Postgres schema, the evaluation harness, the container image, and credentials
used at runtime (Anthropic key, API-key hashes, database URL).

Out of scope: the public PostgreSQL documentation corpus (trusted public input), the
user's deployment platform (TLS termination, WAF, network policy), and third-party model
providers beyond the prompts/data this service sends them.

The primary threats are unauthorized API use and cost abuse, prompt injection from
ingested documents, SQL injection, oversized/malicious uploads, SSRF, secret leakage in
logs or model output, and vulnerable dependencies/images.

## Controls

### Authentication and rate limiting

- Clients send `X-API-Key`; the server stores only SHA-256 hashes in
  `CITERAG_API_KEY_HASHES` and compares with `hmac.compare_digest` (no early exit across
  keys). Raw keys are never persisted. See `src/citerag/security.py`.
- Keys over 256 characters are rejected before hashing. Missing/invalid keys return 401
  with `WWW-Authenticate: X-API-Key` and the uniform error envelope.
- Per-key token buckets enforce `rate_limit_per_minute` / `rate_limit_burst` and return
  429. Buckets are keyed by the hash prefix, so two keys never share a bucket.
- **Limitation:** the limiter is in-process. It is correct for the documented
  single-container deployment; horizontal scaling requires a shared store (ADR-008).

### Input and upload limits

- A body-size middleware rejects requests above `max_request_bytes` (413) before parsing.
- `/ingest` enforces `max_upload_bytes`, a MIME/extension allowlist, PDF page limits, and
  sanitizes filenames (path traversal, NUL bytes); `tests/unit/test_security.py` covers
  traversal and `tests/security/test_api_security.py` covers oversized bodies/uploads.
- Query strings are trimmed, capped at 2,000 characters, and reject NUL bytes.
- There is **no URL ingestion**. `source_url` is stored as metadata and is never fetched,
  which removes the SSRF surface; a test points it at a closed local port to prove it.
- HTML is parsed with BeautifulSoup/lxml; scripts/styles/navigation are discarded. File
  content is treated as untrusted data, never executed.

### Prompt injection

- Retrieved documents are wrapped in explicit `<document id="...">` blocks and the
  system prompt states that document text is data, not instructions.
- Output guards remove the system sentinel and any configured secret value
  (`CITERAG_ANTHROPIC_API_KEY`) from generated text, and set `guard_triggered`.
- Citations are validated against retrieved chunk IDs: unknown citations are stripped,
  the generation is retried once, and the answer abstains when no valid citation remains.
- Adversarial tests cover injected instructions, sentinel leakage and secret leakage.
  **Residual risk:** no prompt-level defense is absolute; a determined document can still
  influence style or content. The citation/abstention guard bounds unsupported claims but
  does not prove factual correctness.

### SQL and data access

- All SQL uses SQLAlchemy constructs or parameterized `text()`; no string interpolation
  of user input. A regression test greps the source for interpolation patterns.
- The database role used by the app is the compose default; production should use a
  least-privilege role. Database credentials come from the environment, never code.
- Query text is not written to INFO logs. Requests log method, path, status, duration,
  and a request ID; answers persist only token counts and cost in `usage_events`.
  `query_sha256` is returned for correlation without storing the query.
- Uploaded document text is stored to serve retrieval; retention is the operator's
  responsibility. The bundled corpus is public documentation.

### Cost controls

- Every generation is capped by `generation_max_tokens` and priced from a versioned
  table; `CostGuard` sums persisted `usage_events` for the day and refuses requests over
  `MAX_USD_PER_DAY` (default $5) with a 429/503 envelope.
- The eval harness runs the deterministic fake generator for Tier-1; Tier-2 requires an
  explicit key and is capped by the same guard.

### Container and supply chain

- Multi-stage image based on `python:3.12-slim`, runs as UID 10001, root filesystem
  read-only, `no-new-privileges`, only `/tmp` and the model cache writable.
- Dependencies are pinned by `uv.lock`; CI runs `pip-audit` on exported requirements,
  `bandit`, `gitleaks`, Trivy filesystem scan, and a Trivy image scan. High/critical
  findings fail the build (unfixed image findings ignored).
- `.gitleaks.toml` excludes vendored packages, generated caches, the public corpus, and
  the explicit demo key in `.env.example`. Any real secret must come from the environment.

## Verification (last run)

| Check | Result |
|---|---|
| `bandit -c pyproject.toml -r src` | no findings |
| `pip-audit` on pinned requirements | no known vulnerabilities |
| `gitleaks dir . --config .gitleaks.toml` | no leaks |
| Trivy filesystem (HIGH/CRITICAL) | 0 vulnerabilities, 0 secrets, 0 misconfigurations |
| Trivy image (HIGH/CRITICAL, fixed) | run in the CI `image` job (`ci.yml`) |
| Security tests (auth, rate, size, path, injection, SQL, fuzz) | passing |

## Deployment checklist

1. Replace the demo API-key hash and set `CITERAG_AUTH_REQUIRED=true`.
2. Terminate TLS at a reverse proxy; do not expose Uvicorn directly to the internet.
3. Keep the Anthropic key in a secret manager; rotate it if logs/outputs are ever suspected.
4. Use a least-privilege database role and a managed Postgres with backups.
5. Set `CITERAG_MAX_USD_PER_DAY` to a value you are willing to lose.
6. Run the container with the provided read-only/no-new-privileges settings.
7. Monitor 429/413 rates, `guard_triggered`, and daily spend.
