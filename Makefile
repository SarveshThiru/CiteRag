SHELL := /bin/sh
PY := uv run
RUN ?= docker compose exec -T api

.PHONY: help install fmt lint type test unit test-security security migrate ingest eval eval-baseline openapi up down logs ci clean coverage-core image image-scan

help:
	@echo "install        uv sync --all-groups"
	@echo "lint           ruff check + format check"
	@echo "type           mypy --strict src/"
	@echo "unit           unit tests (no Docker)"
	@echo "test           full pytest suite with coverage (Docker required)"
	@echo "security       bandit + pip-audit + gitleaks + trivy + security tests"
	@echo "ingest         ingest corpus into fixed + semantic indices (container)"
	@echo "eval           Tier-1 retrieval/eval run (container)"
	@echo "eval-baseline  update baseline; requires JUSTIFICATION=..."
	@echo "up/down        docker compose lifecycle"

install:
	uv sync --all-groups

fmt:
	$(PY) ruff format .
	$(PY) ruff check --fix .

lint:
	$(PY) ruff check .
	$(PY) ruff format --check .

type:
	$(PY) mypy --strict src/

unit:
	$(PY) pytest tests/unit -m "not integration and not functional and not llm" --cov=citerag --cov-report=term-missing

test:
	$(PY) pytest --cov=citerag --cov-report=term-missing --cov-fail-under=85
	$(PY) python scripts/check_core_coverage.py

test-security:
	$(PY) pytest tests/security -m "security and not llm"

coverage-core:
	$(PY) python scripts/check_core_coverage.py

security:
	$(PY) bandit -c pyproject.toml -r src -q
	mkdir -p .cache
	uv export --no-hashes --no-emit-project --format requirements-txt -o .cache/audit-requirements.txt
	$(PY) pip-audit -r .cache/audit-requirements.txt --strict
	gitleaks dir . --config .gitleaks.toml --no-banner --redact
	trivy fs --exit-code 1 --severity HIGH,CRITICAL --scanners vuln,secret,misconfig --skip-dirs .venv --skip-dirs .git --skip-dirs .cache --skip-dirs eval/results .
	$(MAKE) test-security

migrate:
	$(RUN) alembic upgrade head

ingest:
	$(RUN) python -m citerag.ingest --path data/raw --manifest data/corpus.jsonl --strategy fixed --index-name fixed
	$(RUN) python -m citerag.ingest --path data/raw --manifest data/corpus.jsonl --strategy semantic --index-name semantic

eval:
	$(RUN) python -m citerag.eval run --config eval/config.tier1.yaml --no-baseline

eval-baseline:
	@test -n "$(JUSTIFICATION)" || (echo "JUSTIFICATION='why the baseline changes' is required" >&2; exit 1)
	$(RUN) python -m citerag.eval baseline --config eval/config.tier1.yaml --justification "$(JUSTIFICATION)"

openapi:
	$(PY) python scripts/export_openapi.py

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f api

ci:
	$(MAKE) lint
	$(MAKE) type
	$(MAKE) test
	$(MAKE) security
	$(MAKE) eval

image:
	docker build -t citerag:ci .

image-scan: image
	trivy image --exit-code 1 --severity HIGH,CRITICAL citerag:ci

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml
