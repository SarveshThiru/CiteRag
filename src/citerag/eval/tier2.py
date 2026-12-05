"""Tier-2 answer evaluation: generation, deterministic citations, claim-level judge."""

from __future__ import annotations

import json
import re
import statistics
from pathlib import Path
from typing import Any

import anthropic
from openai import AsyncOpenAI

from citerag.answer import AnswerService
from citerag.eval.runner import EvalConfig, Question, _percentile
from citerag.generation import build_generator
from citerag.pricing import CostGuard, PricingTable
from citerag.retrieval import RetrievalService
from citerag.schemas import AnswerRequest
from citerag.settings import Settings

ROOT = Path(__file__).resolve().parents[3]
JUDGE_SYSTEM = "You are a strict claim-support judge. Reply with JSON only, no prose."
_JSON_BLOCK = re.compile(r"\{.*\}", re.S)


class ClaimJudge:
    def __init__(self, settings: Settings, config: EvalConfig, pricing: PricingTable) -> None:
        self._pricing = pricing
        self._template = (ROOT / config.judge_prompt).read_text(encoding="utf-8")
        self.input_tokens = 0
        self.output_tokens = 0

        if settings.generator_provider == "nvidia" and settings.nvidia_api_key:
            self._provider = "nvidia"
            self._model = settings.gen_model
            self._nv_client = AsyncOpenAI(
                api_key=settings.nvidia_api_key.get_secret_value(),
                base_url=settings.nvidia_base_url,
                timeout=settings.generation_timeout_s,
            )
            self._anth_client = None
        elif settings.anthropic_api_key:
            self._provider = "anthropic"
            self._model = config.judge_model
            self._anth_client = anthropic.AsyncAnthropic(
                api_key=settings.anthropic_api_key.get_secret_value()
            )
            self._nv_client = None
        else:
            raise ValueError("judge requires CITERAG_NVIDIA_API_KEY or CITERAG_ANTHROPIC_API_KEY")

    async def judge(
        self, *, question: str, answer: str, evidence: list[str]
    ) -> tuple[list[dict[str, Any]], str | None]:
        payload = {
            "question": question,
            "answer": answer,
            "evidence": evidence,
        }
        prompt = self._template.replace("{{payload}}", json.dumps(payload, ensure_ascii=False))
        if self._provider == "nvidia" and self._nv_client is not None:
            try:
                response = await self._nv_client.chat.completions.create(
                    model=self._model,
                    max_tokens=900,
                    temperature=0.0,
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                    messages=[
                        {"role": "system", "content": JUDGE_SYSTEM},
                        {"role": "user", "content": prompt},
                    ],
                )
            except Exception as exc:
                return [], f"judge API error: {type(exc).__name__}"
            if response.usage:
                self.input_tokens += response.usage.prompt_tokens
                self.output_tokens += response.usage.completion_tokens
            text = response.choices[0].message.content or ""
        else:
            assert self._anth_client is not None
            try:
                response = await self._anth_client.messages.create(
                    model=self._model,
                    max_tokens=900,
                    extra_body={"temperature": 0.0},
                    system=JUDGE_SYSTEM,
                    messages=[{"role": "user", "content": prompt}],
                )
            except anthropic.APIError as exc:
                return [], f"judge API error: {type(exc).__name__}"
            self.input_tokens += response.usage.input_tokens
            self.output_tokens += response.usage.output_tokens
            text = "".join(
                getattr(block, "text", "")
                for block in response.content
                if getattr(block, "type", "") == "text"
            )
        match = _JSON_BLOCK.search(text)
        if not match:
            return [], "judge returned no JSON"
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError:
            return [], "judge returned invalid JSON"
        claims = parsed.get("claims")
        if not isinstance(claims, list):
            return [], "judge JSON missing claims"
        cleaned: list[dict[str, Any]] = []
        for item in claims:
            if not isinstance(item, dict) or "claim" not in item:
                continue
            cleaned.append({"claim": str(item["claim"]), "supported": bool(item.get("supported"))})
        return cleaned, None

    @property
    def cost_usd(self) -> float:
        return self._pricing.judge_cost(self._model, self.input_tokens, self.output_tokens)

    async def aclose(self) -> None:
        if self._nv_client is not None:
            await self._nv_client.close()
        if self._anth_client is not None:
            await self._anth_client.close()


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


async def run_tier2(
    *,
    questions: list[Question],
    settings: Settings,
    pricing: PricingTable,
    config: EvalConfig,
    retrieval: RetrievalService,
    database: Any,
) -> dict[str, Any]:
    if settings.generator_provider == "nvidia":
        if not settings.nvidia_api_key:
            return {
                "status": "blocked",
                "reason": "CITERAG_NVIDIA_API_KEY is not set; no answer evaluation was run",
            }
        generator = build_generator(settings)
    elif settings.anthropic_api_key:
        generator = build_generator(settings.model_copy(update={"generator_provider": "anthropic"}))
    else:
        return {
            "status": "blocked",
            "reason": "Neither CITERAG_NVIDIA_API_KEY nor CITERAG_ANTHROPIC_API_KEY is set",
        }

    answer_service = AnswerService(
        retrieval=retrieval,
        generator=generator,
        pricing=pricing,
        cost_guard=CostGuard(database, settings),
        settings=settings,
    )
    judge = ClaimJudge(settings, config, pricing)
    rows: list[dict[str, Any]] = []
    try:
        for question in questions:
            response = await answer_service.answer(
                AnswerRequest(query=question.text, index_name="semantic", top_k=5, rerank=True)
            )
            evidence = [
                f"[{citation.doc_title}] {citation.quote_span.quote}"
                for citation in response.citations
            ]
            claims: list[dict[str, Any]] = []
            judge_error: str | None = None
            if question.answerable and not response.abstained:
                claims, judge_error = await judge.judge(
                    question=question.text,
                    answer=response.answer,
                    evidence=evidence,
                )
            rows.append(
                {
                    "id": question.id,
                    "split": question.split,
                    "answerable": question.answerable,
                    "abstained": response.abstained,
                    "citation_validity_rate": response.citation_validity_rate,
                    "uncited_sentence_count": response.uncited_sentence_count,
                    "invalid_citation": response.invalid_citation,
                    "retried": response.retried,
                    "claims": len(claims),
                    "supported_claims": sum(1 for claim in claims if claim["supported"]),
                    "judge_error": judge_error,
                    "cost_usd": response.cost_usd,
                    "generate_ms": response.latency_ms.generate_ms,
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                }
            )
    finally:
        await judge.aclose()
        await generator.aclose()

    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    judged = [row for row in answerable if row["claims"] > 0]
    generate_ms = [row["generate_ms"] for row in rows]
    calibration_path = ROOT / "eval" / "judge_calibration.jsonl"
    calibration_rows = (
        [
            json.loads(line)
            for line in calibration_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if calibration_path.exists()
        else []
    )
    return {
        "status": "completed",
        "questions": len(rows),
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "abstention_recall": _ratio(
            sum(1 for row in unanswerable if row["abstained"]), len(unanswerable)
        ),
        "false_abstention_rate": _ratio(
            sum(1 for row in answerable if row["abstained"]), len(answerable)
        ),
        "citation_validity_rate": statistics.fmean([row["citation_validity_rate"] for row in rows])
        if rows
        else 0.0,
        "uncited_sentences_per_answer": statistics.fmean(
            [row["uncited_sentence_count"] for row in rows]
        )
        if rows
        else 0.0,
        "claim_support_rate": _ratio(
            sum(row["supported_claims"] for row in judged), sum(row["claims"] for row in judged)
        ),
        "judged_answers": len(judged),
        "judge_errors": sum(1 for row in rows if row["judge_error"]),
        "p50_generate_ms": _percentile(generate_ms, 50),
        "p95_generate_ms": _percentile(generate_ms, 95),
        "generation_cost_usd": sum(row["cost_usd"] for row in rows),
        "judge_cost_usd": judge.cost_usd,
        "input_tokens": sum(row["input_tokens"] for row in rows),
        "output_tokens": sum(row["output_tokens"] for row in rows),
        "calibration": {
            "human_labeled_answers": len(calibration_rows),
            "status": "ready" if len(calibration_rows) >= 10 else "incomplete",
        },
        "rows": rows,
    }
