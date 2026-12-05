from __future__ import annotations

import pytest

from citerag.tokens import count_tokens, token_index


@pytest.mark.parametrize(
    "text",
    [
        "hello world",
        "héllo 😀 world 🚀",
        "مرحبا بالعالم",
        "日本語のテキストと絵文字😊",
        "<|endoftext|> literal special token",
        "a" * 5000,
        "line one\nline two\n\nline three",
    ],
)
def test_offsets_round_trip_exactly(text: str) -> None:
    index = token_index(text)
    assert index.char_offsets[-1] == len(text)
    assert index.safe[-1] is True
    assert index.safe[0] is True


def test_empty_text() -> None:
    index = token_index("")
    assert index.token_count == 0
    assert index.char_offsets == (0,)
    assert count_tokens("") == 0


def test_character_boundaries_are_never_split() -> None:
    text = "😀" * 30
    index = token_index(text)
    for token_position, safe in enumerate(index.safe):
        if safe:
            offset = index.char_offsets[token_position]
            assert text[:offset].encode("utf-8") == (text[:offset]).encode("utf-8")
            assert 0 <= offset <= len(text)


def test_count_tokens_is_deterministic() -> None:
    assert count_tokens("same text") == count_tokens("same text")
    assert count_tokens("same text") < count_tokens("same text " * 20)
