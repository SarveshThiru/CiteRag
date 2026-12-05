"""Generator adapters: Anthropic happy/error paths with a stub client, plus the fake."""

from __future__ import annotations

from dataclasses import dataclass

import anthropic
import httpx
import pytest

from citerag.errors import UpstreamError
from citerag.generation import (
    AnthropicGenerator,
    FakeGenerator,
    build_generator,
)
from citerag.settings import Settings


@dataclass
class _Block:
    text: str
    type: str = "text"


@dataclass
class _Usage:
    input_tokens: int
    output_tokens: int


@dataclass
class _Response:
    content: list[object]
    usage: _Usage


class _Messages:
    def __init__(self, response: _Response | Exception) -> None:
        self.response = response
        self.kwargs: dict[str, object] = {}

    async def create(self, **kwargs: object) -> _Response:
        self.kwargs = kwargs
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class _Client:
    def __init__(self, response: _Response | Exception) -> None:
        self.messages = _Messages(response)
        self.closed = False

    async def close(self) -> None:
        self.closed = True


def make_generator(response: _Response | Exception) -> tuple[AnthropicGenerator, _Client]:
    generator = AnthropicGenerator(
        api_key="test-key", model="claude-test", timeout_s=1.0, max_retries=0, temperature=0.2
    )
    client = _Client(response)
    generator._client = client  # type: ignore[assignment]
    return generator, client


async def test_anthropic_generator_extracts_text_usage_and_closes() -> None:
    response = _Response(
        content=[_Block(""), _Block("Grounded answer [c:abc]."), _Block("x", type="tool")],
        usage=_Usage(input_tokens=12, output_tokens=7),
    )
    generator, client = make_generator(response)
    assert generator.ready is True
    await generator.warmup()

    result = await generator.generate(system="sys", user="user", max_tokens=64)
    assert result.text == "Grounded answer [c:abc]."
    assert result.input_tokens == 12
    assert result.output_tokens == 7
    assert result.model == "claude-test"
    assert client.messages.kwargs["max_tokens"] == 64
    assert client.messages.kwargs["system"] == "sys"
    assert client.messages.kwargs["extra_body"] == {"temperature": 0.2}

    await generator.aclose()
    assert client.closed is True


async def test_anthropic_generator_maps_api_errors_to_upstream_error() -> None:
    request = httpx.Request("POST", "https://example.test/v1/messages")
    generator, _client = make_generator(anthropic.APIConnectionError(request=request))
    with pytest.raises(UpstreamError):
        await generator.generate(system="sys", user="user", max_tokens=8)


async def test_fake_generator_substitutes_and_truncates() -> None:
    generator = FakeGenerator(answer="Answer [c:{chunk_id}] and more.")
    result = await generator.generate(
        system="s", user='<document id="abc">Text</document>', max_tokens=100
    )
    assert result.text == "Answer [c:abc] and more."
    assert result.model == "fake-generator"

    long = FakeGenerator(answer="x" * 500)
    truncated = await long.generate(
        system="s", user='<document id="abc">Text</document>', max_tokens=10
    )
    assert len(truncated.text) <= 64


def test_build_generator_selects_fake_and_requires_key_for_anthropic() -> None:
    fake = build_generator(Settings(auth_required=False, generator_provider="fake"))
    assert isinstance(fake, FakeGenerator)
    with pytest.raises(ValueError, match="API_KEY"):
        build_generator(Settings(auth_required=False, generator_provider="anthropic"))
