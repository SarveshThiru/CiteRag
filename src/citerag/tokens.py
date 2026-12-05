"""Token accounting and exact token-window offsets.

Offsets always index the *extracted text* stored in documents.raw_text. We cut only at token
boundaries that are also UTF-8 character boundaries, so ``doc_text[start:end] == chunk.text``
for every chunk, including unicode/emoji text.
"""

from __future__ import annotations

import codecs
from dataclasses import dataclass
from functools import lru_cache

import tiktoken


@lru_cache(maxsize=1)
def _encoding() -> tiktoken.Encoding:
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    if not text:
        return 0
    return len(_encoding().encode(text, disallowed_special=()))


@dataclass(frozen=True)
class TokenIndex:
    text: str
    token_count: int
    safe: tuple[bool, ...]
    char_offsets: tuple[int, ...]

    def safe_forward(self, index: int) -> int:
        while index < self.token_count and not self.safe[index]:
            index += 1
        return index

    def safe_backward(self, index: int) -> int:
        while index > 0 and not self.safe[index]:
            index -= 1
        return index


def token_index(text: str) -> TokenIndex:
    """Map every token boundary to a character offset and mark safe (char-aligned) boundaries."""
    encoder = _encoding()
    tokens = encoder.encode(text, disallowed_special=())
    if not tokens:
        return TokenIndex(text=text, token_count=0, safe=(True,), char_offsets=(0,))

    raw = text.encode("utf-8")
    decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")
    safe: list[bool] = [True]
    char_offsets: list[int] = [0]
    byte_pos = 0
    char_pos = 0
    for token in tokens:
        piece = encoder.decode_single_token_bytes(token)
        byte_pos += len(piece)
        char_pos += len(decoder.decode(piece))
        safe.append(byte_pos == len(raw) or (raw[byte_pos] & 0xC0) != 0x80)
        char_offsets.append(char_pos)
    tail = decoder.decode(b"", final=True)
    if tail or char_pos != len(text):
        raise ValueError("tokenizer round-trip did not reproduce the source text")
    return TokenIndex(
        text=text,
        token_count=len(tokens),
        safe=tuple(safe),
        char_offsets=tuple(char_offsets),
    )
