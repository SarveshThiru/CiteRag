"""Answer orchestration with deterministic citation enforcement and cost accounting."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from citerag.citations import (
    ABSTENTION_SENTENCE,
    build_citation_spans,
    enforce_citations,
)
from citerag.generation import GenerationResult, Generator
from citerag.logging import get_logger
from citerag.pricing import CostGuard, PricingTable
from citerag.prompt import (
    PROMPT_VERSION,
    build_prompt,
    build_retry_prompt,
    scrub_output,
)
from citerag.retrieval import RetrievalService
from citerag.schemas import (
    AnswerLatency,
    AnswerRequest,
    AnswerResponse,
    Citation,
    QuoteSpan,
    Usage,
)
from citerag.settings import Settings
from citerag.tokens import count_tokens

log = get_logger(__name__)


@dataclass(frozen=True)
class _GenerationPass:
    result: GenerationResult
    text: str
    guard_triggered: bool


class AnswerService:
    def __init__(
        self,
        *,
        retrieval: RetrievalService,
        generator: Generator,
        pricing: PricingTable,
        cost_guard: CostGuard,
        settings: Settings,
    ) -> None:
        self._retrieval = retrieval
        self._generator = generator
        self._pricing = pricing
        self._cost_guard = cost_guard
        self._settings = settings

    async def _generate(self, system: str, user: str) -> _GenerationPass:
        await self._cost_guard.check()
        result = await self._generator.generate(
            system=system, user=user, max_tokens=self._settings.generation_max_tokens
        )
        text, guarded = scrub_output(result.text, self._settings.secret_values)
        return _GenerationPass(result=result, text=text, guard_triggered=guarded)

    async def answer(self, request: AnswerRequest) -> AnswerResponse:
        started = time.perf_counter()
        outcome = await self._retrieval.search(request)
        records = {result.record.chunk_id: result.record for result in outcome.results}
        ordered = [records[result.record.chunk_id] for result in outcome.results]

        embedding_tokens = (
            count_tokens(self._settings.embedding_query_prefix + request.query)
            if request.dense
            else 0
        )
        embedding_cost = (
            self._pricing.embedding_cost(self._retrieval.embeddings.model_name, embedding_tokens)
            if request.dense
            else 0.0
        )

        if not ordered:
            total_ms = (time.perf_counter() - started) * 1000.0
            await self._cost_guard.record(
                kind="embedding",
                model=self._retrieval.embeddings.model_name,
                input_tokens=embedding_tokens,
                output_tokens=0,
                cost_usd=embedding_cost,
            )
            return AnswerResponse(
                answer=ABSTENTION_SENTENCE,
                citations=[],
                abstained=True,
                invalid_citation=False,
                retried=False,
                uncited_sentence_count=0,
                citation_validity_rate=1.0,
                usage=Usage(input_tokens=0, output_tokens=0, generator_model=self._generator.name),
                latency_ms=AnswerLatency(
                    embed_ms=outcome.latency_ms["embed"],
                    dense_ms=outcome.latency_ms["dense"],
                    lexical_ms=outcome.latency_ms["lexical"],
                    fusion_ms=outcome.latency_ms["fusion"],
                    rerank_ms=outcome.latency_ms["rerank"],
                    generate_ms=0.0,
                    total_ms=total_ms,
                ),
                cost_usd=round(embedding_cost, 6),
                guard_triggered=False,
                prompt_version=PROMPT_VERSION,
            )

        system, user, selected = build_prompt(request.query, ordered, self._settings)
        allowed = {record.chunk_id for record in selected}
        selected_by_id = {record.chunk_id: record for record in selected}

        generate_started = time.perf_counter()
        passes: list[_GenerationPass] = [await self._generate(system, user)]
        final = enforce_citations(passes[0].text, allowed)
        retried = False
        if final.invalid_ids and request.retry_on_invalid_citation and not final.abstained:
            retried = True
            retry_system, retry_user, retry_selected = build_retry_prompt(
                request.query, selected, self._settings, final.invalid_ids
            )
            selected = retry_selected
            selected_by_id = {record.chunk_id: record for record in selected}
            allowed = set(selected_by_id)
            passes.append(await self._generate(retry_system, retry_user))
            final = enforce_citations(passes[-1].text, allowed)
        generate_ms = (time.perf_counter() - generate_started) * 1000.0

        citation_spans = build_citation_spans(final.valid_ids, selected_by_id, final.text)
        citations = [
            Citation(
                chunk_id=span.chunk_id,
                doc_id=span.doc_id,
                doc_title=span.doc_title,
                source_url=span.source_url,
                section_path=span.section_path,
                quote_span=QuoteSpan(
                    char_start=span.char_start, char_end=span.char_end, quote=span.quote
                ),
            )
            for span in citation_spans
        ]
        input_tokens = sum(item.result.input_tokens for item in passes)
        output_tokens = sum(item.result.output_tokens for item in passes)
        generation_cost = sum(
            self._pricing.generation_cost(
                item.result.model, item.result.input_tokens, item.result.output_tokens
            )
            for item in passes
        )
        total_cost = embedding_cost + generation_cost
        await self._cost_guard.record(
            kind="embedding",
            model=self._retrieval.embeddings.model_name,
            input_tokens=embedding_tokens,
            output_tokens=0,
            cost_usd=embedding_cost,
        )
        await self._cost_guard.record(
            kind="generation",
            model=passes[-1].result.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=generation_cost,
        )
        total_ms = (time.perf_counter() - started) * 1000.0
        guard_triggered = any(item.guard_triggered for item in passes)
        log.info(
            "answer_complete",
            extra={
                "query_sha256": hashlib.sha256(request.query.encode()).hexdigest()[:16],
                "abstained": final.abstained,
                "invalid_citation": bool(final.invalid_ids),
                "citation_count": len(citations),
                "uncited_sentences": final.uncited_sentence_count,
                "retried": retried,
                "guard_triggered": guard_triggered,
                "cost_usd": round(total_cost, 6),
            },
        )
        return AnswerResponse(
            answer=final.text,
            citations=citations,
            abstained=final.abstained,
            invalid_citation=bool(final.invalid_ids),
            retried=retried,
            uncited_sentence_count=final.uncited_sentence_count,
            citation_validity_rate=final.validity_rate,
            usage=Usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                generator_model=passes[-1].result.model,
            ),
            latency_ms=AnswerLatency(
                embed_ms=outcome.latency_ms["embed"],
                dense_ms=outcome.latency_ms["dense"],
                lexical_ms=outcome.latency_ms["lexical"],
                fusion_ms=outcome.latency_ms["fusion"],
                rerank_ms=outcome.latency_ms["rerank"],
                generate_ms=generate_ms,
                total_ms=total_ms,
            ),
            cost_usd=round(total_cost, 6),
            guard_triggered=guard_triggered,
            prompt_version=PROMPT_VERSION,
        )
