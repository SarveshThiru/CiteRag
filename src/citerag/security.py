"""Authentication and per-key token-bucket rate limiting."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import time
from dataclasses import dataclass

from citerag.errors import AuthenticationError, RateLimitError
from citerag.settings import Settings


class ApiKeyAuthenticator:
    def __init__(self, settings: Settings) -> None:
        self._hashes = settings.api_key_hash_set
        self._required = settings.auth_required

    def authenticate(self, raw_key: str | None) -> str:
        if not self._required and not self._hashes:
            return "anonymous"
        if not raw_key:
            raise AuthenticationError("missing X-API-Key header")
        if len(raw_key) > 256:
            raise AuthenticationError("invalid API key")
        digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        valid = False
        for known in self._hashes:
            valid |= hmac.compare_digest(digest, known)
        if not valid:
            raise AuthenticationError("invalid API key")
        return digest[:12]


@dataclass
class _Bucket:
    tokens: float
    updated: float


class TokenBucketLimiter:
    """In-process limiter. Honest for one container; use Redis/DB when scaling out (ADR-008)."""

    def __init__(self, per_minute: int, burst: int) -> None:
        self._rate_per_second = per_minute / 60.0
        self._burst = float(max(burst, 1))
        self._buckets: dict[str, _Bucket] = {}
        self._lock = asyncio.Lock()

    async def allow(self, key: str) -> bool:
        now = time.monotonic()
        async with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=self._burst, updated=now)
                self._buckets[key] = bucket
            elapsed = max(0.0, now - bucket.updated)
            bucket.tokens = min(self._burst, bucket.tokens + elapsed * self._rate_per_second)
            bucket.updated = now
            if bucket.tokens < 1.0:
                return False
            bucket.tokens -= 1.0
            return True


def require_non_empty_key(key: str) -> None:
    if not key:
        raise RateLimitError("empty rate-limit key")
