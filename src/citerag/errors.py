"""Typed application errors, mapped to HTTP responses at the API boundary."""

from __future__ import annotations


class CiteRagError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class BadRequestError(CiteRagError):
    status_code = 400
    code = "bad_request"


class AuthenticationError(CiteRagError):
    status_code = 401
    code = "unauthorized"


class RateLimitError(CiteRagError):
    status_code = 429
    code = "rate_limited"


class PayloadTooLargeError(CiteRagError):
    status_code = 413
    code = "payload_too_large"


class CostLimitError(CiteRagError):
    status_code = 429
    code = "daily_cost_limit_exceeded"


class ServiceUnavailableError(CiteRagError):
    status_code = 503
    code = "service_unavailable"


class UpstreamError(CiteRagError):
    status_code = 502
    code = "upstream_error"
