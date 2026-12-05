"""Generator interface: Anthropic, NVIDIA (OpenAI-compatible), deterministic fake.

NVIDIA endpoint: integrate.api.nvidia.com/v1.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Protocol

import anthropic
from openai import AsyncOpenAI

from citerag.errors import UpstreamError
from citerag.logging import get_logger
from citerag.settings import Settings
from citerag.tokens import count_tokens

log = get_logger(__name__)

ABSTENTION_SENTENCE = "I can't find this in the provided documents."
_DOCUMENT_ID = re.compile(r'<document id="([^"]+)"')


@dataclass(frozen=True)
class GenerationResult:
    text: str
    input_tokens: int
    output_tokens: int
    model: str


class Generator(Protocol):
    name: str

    @property
    def ready(self) -> bool: ...

    async def warmup(self) -> None: ...

    async def generate(self, *, system: str, user: str, max_tokens: int) -> GenerationResult: ...

    async def aclose(self) -> None: ...


class AnthropicGenerator:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float,
        max_retries: int,
        temperature: float = 0.0,
    ) -> None:
        self.name = model
        self._model = model
        self._temperature = temperature
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key,
            timeout=timeout_s,
            max_retries=max_retries,
        )

    @property
    def ready(self) -> bool:
        return True

    async def warmup(self) -> None:
        return None

    async def generate(self, *, system: str, user: str, max_tokens: int) -> GenerationResult:
        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=max_tokens,
                extra_body={"temperature": self._temperature},
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        except anthropic.APIError as exc:
            log.error("generator_upstream_error", extra={"error_type": type(exc).__name__})
            raise UpstreamError("generator request failed") from exc
        text = "".join(
            getattr(block, "text", "")
            for block in response.content
            if getattr(block, "type", "") == "text"
        ).strip()
        return GenerationResult(
            text=text,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            model=self._model,
        )

    async def aclose(self) -> None:
        await self._client.close()


class NvidiaGenerator:
    """NVIDIA Nemotron/OpenAI-compatible generator."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout_s: float,
        max_retries: int,
        temperature: float = 0.0,
    ) -> None:
        self.name = model
        self._model = model
        self._temperature = temperature
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout_s,
            max_retries=max_retries,
        )

    @property
    def ready(self) -> bool:
        return True

    async def warmup(self) -> None:
        return None

    async def generate(self, *, system: str, user: str, max_tokens: int) -> GenerationResult:
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                max_tokens=max_tokens,
                temperature=self._temperature,
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
        except Exception as exc:
            log.error("generator_upstream_error", extra={"error_type": type(exc).__name__})
            raise UpstreamError("generator request failed") from exc
        text = response.choices[0].message.content or ""
        usage = response.usage
        return GenerationResult(
            text=text.strip(),
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            model=self._model,
        )

    async def aclose(self) -> None:
        await self._client.close()


class FakeGenerator:
    """Deterministic test double. It never calls a network service."""

    name = "fake-generator"

    def __init__(
        self,
        *,
        answer: str | None = None,
        abstain: bool = False,
        invalid_citation: bool = False,
        delay_s: float = 0.0,
    ) -> None:
        self._answer = answer
        self._abstain = abstain
        self._invalid_citation = invalid_citation
        self._delay_s = delay_s
        self.model = self.name

    @property
    def ready(self) -> bool:
        return True

    async def warmup(self) -> None:
        return None

    async def generate(self, *, system: str, user: str, max_tokens: int) -> GenerationResult:
        if self._delay_s:
            await asyncio.sleep(self._delay_s)
        ids = _DOCUMENT_ID.findall(user)
        if self._answer is not None:
            text = self._answer.replace("{chunk_id}", ids[0] if ids else "missing")
        elif self._abstain or not ids:
            text = ABSTENTION_SENTENCE
        else:
            text = f"The retrieved documentation states the relevant detail [c:{ids[0]}]."
        if self._invalid_citation and ids:
            text = f"{text} A made-up source is also relevant [c:deadbeef]."
        text = text[: max(max_tokens * 4, 64)]
        input_tokens = count_tokens(system) + count_tokens(user)
        return GenerationResult(
            text=text,
            input_tokens=input_tokens,
            output_tokens=count_tokens(text),
            model=self.name,
        )

    async def aclose(self) -> None:
        return None


def build_generator(settings: Settings) -> Generator:
    if settings.generator_provider == "fake":
        return FakeGenerator()
    if settings.generator_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("anthropic generator requires CITERAG_ANTHROPIC_API_KEY")
        return AnthropicGenerator(
            api_key=settings.anthropic_api_key.get_secret_value(),
            model=settings.gen_model,
            timeout_s=settings.generation_timeout_s,
            max_retries=settings.generation_retries,
            temperature=settings.generation_temperature,
        )
    if settings.generator_provider == "nvidia":
        if not settings.nvidia_api_key:
            raise ValueError("nvidia generator requires CITERAG_NVIDIA_API_KEY")
        return NvidiaGenerator(
            api_key=settings.nvidia_api_key.get_secret_value(),
            base_url=settings.nvidia_base_url,
            model=settings.gen_model,
            timeout_s=settings.generation_timeout_s,
            max_retries=settings.generation_retries,
            temperature=settings.generation_temperature,
        )
    raise ValueError(f"unknown generator_provider: {settings.generator_provider}")
