"""Offline evaluation harness: retrieval ablations, latency, gates, and Tier-2 answers."""

from __future__ import annotations

import asyncio
import json
import math
import os
import statistics
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from citerag.db import Database, create_engine
from citerag.embeddings import build_embedding_provider
from citerag.eval_metrics import (
    GoldSpan,
    RetrievedSpan,
    bootstrap_ci,
    evidence_recall_at_k,
    mrr,
    ndcg_at_k,
    recall_at_k,
)
from citerag.pricing import PricingTable
from citerag.rerank import build_reranker
from citerag.retrieval import RetrievalService
from citerag.schemas import SearchRequest
from citerag.settings import Settings
from citerag.tokens import count_tokens

ROOT = Path(__file__).resolve().parents[3]


class AblationConfig(BaseModel):
    dense: bool = True
    lexical: bool = True
    fusion: Literal["rrf", "weighted"] = "rrf"
    rerank: bool = False


class LatencyConfig(BaseModel):
    requests: int = 200
    warmup: int = 20
    index_name: str = "fixed"
    query_pool: list[str] = Field(default_factory=list)


class Gates(BaseModel):
    recall_at_5: float = 0.75
    mrr: float = 0.55
    p95_ms: float = 3000.0


class EvalConfig(BaseModel):
    database_url: str
    golden_set: str = "eval/golden_set.jsonl"
    pricing: str = "eval/pricing.yaml"
    baseline: str = "eval/baseline.json"
    results_dir: str = "eval/results"
    indices: list[str] = Field(default_factory=lambda: ["fixed", "semantic"])
    top_k: int = 5
    rerank_n: int = 30
    default_ablation: str = "hybrid_rrf_rerank"
    ablations: dict[str, AblationConfig]
    latency: LatencyConfig = Field(default_factory=LatencyConfig)
    gates: Gates = Field(default_factory=Gates)
    baseline_tolerance: dict[str, float] = Field(
        default_factory=lambda: {"recall_at_5": 0.02, "mrr": 0.02, "p95_pct": 0.2}
    )
    judge_model: str = "claude-sonnet-4-5"
    judge_prompt: str = "eval/judge_prompt_v1.txt"

    @classmethod
    def load(cls, path: Path) -> EvalConfig:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        # The same config works on the host (localhost:5433) and inside Compose (db:5432).
        override = os.getenv("CITERAG_EVAL_DATABASE_URL") or os.getenv("CITERAG_DATABASE_URL")
        if override:
            data["database_url"] = override
        return cls.model_validate(data)


@dataclass(frozen=True)
class Question:
    id: str
    split: str
    kind: str
    answerable: bool
    text: str
    gold: tuple[GoldSpan, ...]


def load_questions(path: Path) -> list[Question]:
    questions: list[Question] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if any("doc_id" not in item for item in row["evidence"]):
            raise ValueError(
                f"{row['id']} is missing computed spans; run scripts/validate_gold.py --write"
            )
        gold = tuple(
            GoldSpan(
                doc_id=item["doc_id"],
                char_start=int(item["char_start"]),
                char_end=int(item["char_end"]),
            )
            for item in row["evidence"]
        )
        questions.append(
            Question(
                id=row["id"],
                split=row["split"],
                kind=row["type"],
                answerable=bool(row["answerable"]),
                text=row["question"],
                gold=gold,
            )
        )
    return questions


def _summary(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    low, high = bootstrap_ci(values)
    return {"mean": statistics.fmean(values), "ci_low": low, "ci_high": high}


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = min(len(ordered) - 1, max(0, math.ceil(percentile / 100.0 * len(ordered)) - 1))
    return ordered[position]


async def evaluate_index(
    service: RetrievalService,
    questions: list[Question],
    *,
    index_name: str,
    ablation_name: str,
    ablation: AblationConfig,
    top_k: int,
    rerank_n: int,
) -> dict[str, Any]:
    per_question: dict[str, list[dict[str, float]]] = {"dev": [], "held_out": [], "all": []}
    for question in questions:
        if not question.answerable:
            continue
        request = SearchRequest(
            query=question.text,
            index_name=index_name,
            top_k=top_k,
            dense=ablation.dense,
            lexical=ablation.lexical,
            fusion=ablation.fusion,
            rerank=ablation.rerank,
            rerank_n=rerank_n if ablation.rerank else None,
        )
        outcome = await service.search(request)
        retrieved = [
            RetrievedSpan(
                chunk_id=result.record.chunk_id,
                doc_id=result.record.doc_id,
                char_start=result.record.char_start,
                char_end=result.record.char_end,
                rank=result.final_rank,
            )
            for result in outcome.results
        ]
        row = {
            "recall_at_5": recall_at_k(question.gold, retrieved, 5),
            "evidence_recall_at_5": evidence_recall_at_k(question.gold, retrieved, 5),
            "mrr": mrr(question.gold, retrieved),
            "ndcg_at_10": ndcg_at_k(question.gold, retrieved, 10),
        }
        per_question[question.split].append(row)
        per_question["all"].append(row)

    result: dict[str, Any] = {"ablation": ablation_name, "index_name": index_name}
    for split, rows in per_question.items():
        metrics = sorted(rows[0]) if rows else []
        result[split] = {metric: _summary([row[metric] for row in rows]) for metric in metrics}
    return result


async def measure_latency(
    service: RetrievalService,
    questions: list[Question],
    config: EvalConfig,
) -> dict[str, Any]:
    pool = config.latency.query_pool or [q.text for q in questions if q.answerable][:4]
    if not pool:
        raise ValueError("latency query pool is empty")
    request_kwargs: dict[str, Any] = {
        "index_name": config.latency.index_name,
        "top_k": config.top_k,
        "rerank": True,
        "rerank_n": config.rerank_n,
    }

    async def one(query: str) -> dict[str, float]:
        outcome = await service.search(SearchRequest(query=query, **request_kwargs))
        return outcome.latency_ms

    for index in range(config.latency.warmup):
        await one(pool[index % len(pool)])
    samples = [await one(pool[index % len(pool)]) for index in range(config.latency.requests)]
    total = [sample["total"] for sample in samples]
    stages = sorted(samples[0]) if samples else []
    return {
        "index_name": config.latency.index_name,
        "requests": len(samples),
        "warmup": config.latency.warmup,
        "p50_ms": _percentile(total, 50),
        "p95_ms": _percentile(total, 95),
        "mean_ms": statistics.fmean(total) if total else 0.0,
        "stage_p95_ms": {
            stage: _percentile([sample[stage] for sample in samples], 95) for stage in stages
        },
    }


def cost_per_1k(
    questions: list[Question],
    *,
    model_name: str,
    pricing: PricingTable,
    query_prefix: str,
) -> float:
    answerable = [question for question in questions if question.answerable]
    tokens = sum(count_tokens(query_prefix + question.text) for question in answerable)
    average_tokens = tokens / max(1, len(answerable))
    return pricing.embedding_cost(model_name, int(average_tokens)) * 1000


def evaluate_gates(
    retrieval: dict[str, Any],
    latency: dict[str, Any],
    config: EvalConfig,
) -> list[dict[str, Any]]:
    gates: list[dict[str, Any]] = []
    for index_name in config.indices:
        default = retrieval[index_name][config.default_ablation]["dev"]
        for metric in ("recall_at_5", "mrr"):
            value = float(default[metric]["mean"])
            threshold = float(getattr(config.gates, metric))
            gates.append(
                {
                    "name": f"{index_name}:{metric}",
                    "value": value,
                    "threshold": threshold,
                    "status": "PASS" if value >= threshold else "FAIL",
                }
            )
    p95 = float(latency["p95_ms"])
    gates.append(
        {
            "name": "p95_ms",
            "value": p95,
            "threshold": config.gates.p95_ms,
            "status": "PASS" if p95 <= config.gates.p95_ms else "FAIL",
        }
    )
    return gates


def compare_baseline(
    retrieval: dict[str, Any],
    latency: dict[str, Any],
    baseline: dict[str, Any] | None,
    config: EvalConfig,
) -> dict[str, Any]:
    if baseline is None:
        return {"status": "no_baseline", "deltas": {}}
    deltas: dict[str, Any] = {}
    regressions: list[str] = []
    tolerance: dict[str, float] = config.baseline_tolerance
    for index_name in config.indices:
        previous = baseline["retrieval"][index_name][config.default_ablation]["dev"]
        current = retrieval[index_name][config.default_ablation]["dev"]
        for metric in ("recall_at_5", "mrr"):
            delta = float(current[metric]["mean"]) - float(previous[metric]["mean"])
            deltas[f"{index_name}:{metric}"] = delta
            if delta < -float(tolerance[metric]):
                regressions.append(f"{index_name}:{metric} {delta:+.4f}")
    previous_p95 = float(baseline["latency"]["p95_ms"])
    current_p95 = float(latency["p95_ms"])
    delta = current_p95 - previous_p95
    deltas["p95_ms"] = delta
    if current_p95 > previous_p95 * (1.0 + float(tolerance["p95_pct"])) + 100.0:
        regressions.append(f"p95_ms {delta:+.1f}ms")
    return {
        "status": "regression" if regressions else "pass",
        "deltas": deltas,
        "regressions": regressions,
        "justification": baseline.get("justification", ""),
    }


def _markdown(report: dict[str, Any], config: EvalConfig) -> str:
    lines = [
        "# CiteRAG evaluation report",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Retrieval ablations (dev split, mean; 95% bootstrap CI)",
        "",
        "| Index | Ablation | Recall@5 | Evidence recall@5 | MRR | nDCG@10 |",
        "|---|---|---|---|---|---|",
    ]
    for index_name, ablations in report["retrieval"].items():
        for ablation_name, result in ablations.items():
            dev = result["dev"]
            lines.append(
                f"| {index_name} | {ablation_name} | "
                f"{dev['recall_at_5']['mean']:.3f} "
                f"[{dev['recall_at_5']['ci_low']:.3f}, {dev['recall_at_5']['ci_high']:.3f}] | "
                f"{dev['evidence_recall_at_5']['mean']:.3f} | "
                f"{dev['mrr']['mean']:.3f} "
                f"[{dev['mrr']['ci_low']:.3f}, {dev['mrr']['ci_high']:.3f}] | "
                f"{dev['ndcg_at_10']['mean']:.3f} |"
            )
    lines += [
        "",
        "## Held-out split (answerable questions; G5 comparison, never tuned)",
        "",
        "| Index | Dense recall@5 | Hybrid+rerank recall@5 | Dense MRR | Hybrid+rerank MRR |",
        "|---|---|---|---|---|",
    ]
    for index_name, ablations in report["retrieval"].items():
        dense = ablations["dense"]["held_out"]
        hybrid = ablations[config.default_ablation]["held_out"]
        lines.append(
            f"| {index_name} | {dense['recall_at_5']['mean']:.3f} | "
            f"{hybrid['recall_at_5']['mean']:.3f} | "
            f"{dense['mrr']['mean']:.3f} | {hybrid['mrr']['mean']:.3f} |"
        )
    latency = report["latency"]
    lines += [
        "",
        "## Latency",
        "",
        f"{latency['requests']} warm requests on `{latency['index_name']}`: "
        f"p50 {latency['p50_ms']:.1f} ms, p95 {latency['p95_ms']:.1f} ms, "
        f"mean {latency['mean_ms']:.1f} ms.",
        "",
        f"Retrieval cost per 1k queries: ${report['cost_per_1k_queries_usd']:.4f}.",
        "",
        "## Gates",
        "",
        "| Gate | Value | Threshold | Status |",
        "|---|---|---|---|",
    ]
    for gate in report["gates"]:
        lines.append(
            f"| {gate['name']} | {gate['value']:.4f} | {gate['threshold']:.4f} | "
            f"**{gate['status']}** |"
        )
    lines += ["", f"Baseline: **{report['baseline']['status']}**"]
    if report["baseline"]["status"] == "regression":
        lines.append("")
        lines.append("Regressions: " + ", ".join(report["baseline"]["regressions"]))
    tier2 = report.get("tier2", {})
    lines += ["", f"Tier-2 answer evaluation: **{tier2.get('status', 'not_run')}**"]
    if tier2.get("reason"):
        lines.append(f"Reason: {tier2['reason']}")
    lines.append("")
    return "\n".join(lines)


async def run_eval(config_path: Path, *, tier2: bool = False, use_baseline: bool = True) -> int:
    config = EvalConfig.load(config_path)
    base = Settings(auth_required=False)
    settings = base.model_copy(
        update={
            "database_url": config.database_url,
            "pricing_path": ROOT / config.pricing,
            "embedding_provider": "local",
            "reranker_provider": "cross_encoder",
            "generator_provider": base.generator_provider if tier2 else "fake",
            "log_level": "WARNING",
        }
    )
    questions = load_questions(ROOT / config.golden_set)
    database = Database(create_engine(settings))
    embeddings = build_embedding_provider(settings)
    reranker = build_reranker(settings)
    pricing = PricingTable.load(ROOT / config.pricing)
    retrieval_service = RetrievalService(
        database=database, embeddings=embeddings, reranker=reranker, settings=settings
    )
    started = time.perf_counter()
    retrieval: dict[str, Any] = {}
    report: dict[str, Any] = {}
    try:
        await asyncio.gather(embeddings.warmup(), reranker.warmup())
        for index_name in config.indices:
            retrieval[index_name] = {}
            for ablation_name, ablation in config.ablations.items():
                print(f"evaluating {index_name}/{ablation_name} ...")
                retrieval[index_name][ablation_name] = await evaluate_index(
                    retrieval_service,
                    questions,
                    index_name=index_name,
                    ablation_name=ablation_name,
                    ablation=ablation,
                    top_k=config.top_k,
                    rerank_n=config.rerank_n,
                )
        print("measuring latency ...")
        latency = await measure_latency(retrieval_service, questions, config)

        baseline_path = ROOT / config.baseline
        baseline = (
            json.loads(baseline_path.read_text(encoding="utf-8"))
            if use_baseline and baseline_path.exists()
            else None
        )
        report = {
            "generated_at": datetime.now(UTC).isoformat(),
            "elapsed_s": round(time.perf_counter() - started, 1),
            "golden_set": {
                "questions": len(questions),
                "dev": sum(1 for q in questions if q.split == "dev"),
                "held_out": sum(1 for q in questions if q.split == "held_out"),
                "answerable": sum(1 for q in questions if q.answerable),
            },
            "providers": {
                "embeddings": embeddings.model_name,
                "reranker": reranker.name,
                "generator": settings.generator_provider if tier2 else "fake",
            },
            "retrieval": retrieval,
            "latency": latency,
            "cost_per_1k_queries_usd": cost_per_1k(
                questions,
                model_name=embeddings.model_name,
                pricing=pricing,
                query_prefix=settings.embedding_query_prefix,
            ),
            "gates": evaluate_gates(retrieval, latency, config),
            "baseline": compare_baseline(retrieval, latency, baseline, config),
            "tier2": {"status": "not_run"},
        }
        if tier2:
            from citerag.eval.tier2 import run_tier2  # noqa: PLC0415 - avoids circular import

            report["tier2"] = await run_tier2(
                questions=questions,
                settings=settings,
                pricing=pricing,
                config=config,
                retrieval=retrieval_service,
                database=database,
            )
    finally:
        await database.dispose()

    results_dir = ROOT / config.results_dir
    results_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    (results_dir / f"{stamp}.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8"
    )
    (results_dir / "latest.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8"
    )
    (results_dir / "latest.md").write_text(_markdown(report, config), encoding="utf-8")
    print(_markdown(report, config))
    failed = any(gate["status"] == "FAIL" for gate in report["gates"])
    failed = failed or report["baseline"]["status"] == "regression"
    return 1 if failed else 0


async def write_baseline(config_path: Path, justification: str) -> int:
    config = EvalConfig.load(config_path)
    results_path = ROOT / config.results_dir / "latest.json"
    if not results_path.exists():
        print("run `citerag.eval run` first; latest.json is missing")
        return 1
    report = json.loads(results_path.read_text(encoding="utf-8"))
    baseline = {
        "created_at": datetime.now(UTC).isoformat(),
        "justification": justification,
        "retrieval": report["retrieval"],
        "latency": report["latency"],
    }
    (ROOT / config.baseline).write_text(
        json.dumps(baseline, indent=2, default=str), encoding="utf-8"
    )
    print(f"wrote baseline to {config.baseline}: {justification}")
    return 0
