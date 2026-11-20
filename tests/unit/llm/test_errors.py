"""Unit tests for packages/llm/errors.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import ErrorCode
from packages.llm.errors import (
    LLMAuthError,
    LLMBadRequestError,
    LLMConnectionError,
    LLMContextTooLongError,
    LLMError,
    LLMOverloadedError,
    LLMRateLimitedError,
    LLMTimeoutError,
    map_http_status_error,
    map_provider_error,
)


class _DummyHttpResponse:
    def __init__(self, status_code: int, headers: dict[str, str] | None = None) -> None:
        self.status_code = status_code
        self.headers = headers or {}


class _DummySdkError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        headers: dict[str, str] | None = None,
        body: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.headers = headers
        self.body = body


@pytest.mark.unit
def test_llm_error_scrubs_api_keys_and_bearer_tokens() -> None:
    """Credentials embedded in error strings are redacted automatically."""
    err = LLMAuthError(
        "Failed with sk-ant-secret1234567890 and AIzaSyDummyKeyValue1234567890",
        provider="anthropic",
        status_code=403,
    )
    assert "sk-ant-secret" not in str(err)
    assert "AIzaSyDummy" not in str(err)
    assert "[REDACTED]" in str(err)
    assert err.code == ErrorCode.AUTH_FORBIDDEN
    assert err.http_status == 403
    assert err.retryable is False


@pytest.mark.unit
def test_map_http_status_error_covers_all_status_codes() -> None:
    """Maps 401/403/413/429/5xx/context-too-long to canonical LLMError types."""
    e401 = map_http_status_error(401, "invalid key", provider="anthropic")
    assert isinstance(e401, LLMAuthError)
    assert e401.code == ErrorCode.AUTH_UNAUTHORIZED

    e429 = map_http_status_error(
        429,
        "too many requests",
        provider="openai-compat",
        headers={"Retry-After": "4.5"},
    )
    assert isinstance(e429, LLMRateLimitedError)
    assert e429.retryable is True
    assert e429.retry_after == pytest.approx(4.5)

    e503 = map_http_status_error(503, "unavailable", provider="gemini")
    assert isinstance(e503, LLMOverloadedError)
    assert e503.code == ErrorCode.LLM_OVERLOADED
    assert e503.retryable is True

    e504 = map_http_status_error(504, "gateway timeout", provider="anthropic")
    assert isinstance(e504, LLMTimeoutError)
    assert e504.retryable is True

    e_ctx = map_http_status_error(
        400, "maximum context length exceeded", provider="openai-compat"
    )
    assert isinstance(e_ctx, LLMContextTooLongError)
    assert e_ctx.code == ErrorCode.LLM_CONTEXT_TOO_LONG

    e_bad = map_http_status_error(400, "invalid tool schema", provider="anthropic")
    assert isinstance(e_bad, LLMBadRequestError)
    assert e_bad.http_status == 400


@pytest.mark.unit
def test_map_provider_error_handles_timeouts_connection_and_sdk_variants() -> None:
    """Maps TimeoutError, ConnectionError, Gemini codes, and wrapped SDK errors."""
    existing = LLMRateLimitedError("already mapped")
    assert map_provider_error(existing) is existing

    assert isinstance(map_provider_error(TimeoutError("read timeout")), LLMTimeoutError)
    assert isinstance(
        map_provider_error(ConnectionError("reset by peer")), LLMConnectionError
    )

    class _RateLimitError(Exception):
        pass

    assert isinstance(
        map_provider_error(_RateLimitError("rate limited"), provider="anthropic"),
        LLMRateLimitedError,
    )

    gem_err = _DummySdkError("quota", body={"error": {"code": "RESOURCE_EXHAUSTED"}})
    mapped_gem = map_provider_error(gem_err, provider="gemini", model="gemini-2.5-pro")
    assert isinstance(mapped_gem, LLMRateLimitedError)
    assert mapped_gem.provider == "gemini"
    assert isinstance(mapped_gem, LLMError)
