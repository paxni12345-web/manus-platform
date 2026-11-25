"""Unit tests for agent_sdk.errors mapping from codes and HTTP statuses."""

from __future__ import annotations

import pytest
from agent_sdk.errors import (
    AgentSDKError,
    AuthenticationError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    QuotaExceededError,
    RateLimitedError,
    ServerError,
    ValidationError,
    error_from_response,
)


@pytest.mark.parametrize(
    ("code", "expected_cls"),
    [
        ("AUTH_UNAUTHORIZED", AuthenticationError),
        ("AUTH_TOKEN_EXPIRED", AuthenticationError),
        ("AUTH_FORBIDDEN", ForbiddenError),
        ("QUOTA_EXCEEDED", QuotaExceededError),
        ("RATE_LIMITED", RateLimitedError),
        ("NOT_FOUND_TASK", NotFoundError),
        ("INVALID_TRANSITION", ConflictError),
        ("VALIDATION_ERROR", ValidationError),
        ("SANDBOX_TIMEOUT", ServerError),
    ],
)
def test_error_from_response_maps_known_codes(
    code: str, expected_cls: type[AgentSDKError]
) -> None:
    err = error_from_response(
        400,
        {
            "code": code,
            "message": "boom",
            "request_id": "req-1",
            "hint": "retry later",
            "details": {"field": "x"},
        },
    )
    assert isinstance(err, expected_cls)
    assert err.code == code
    assert err.request_id == "req-1"
    assert err.hint == "retry later"
    assert err.details == {"field": "x"}


@pytest.mark.parametrize(
    ("status_code", "expected_cls"),
    [
        (400, ValidationError),
        (401, AuthenticationError),
        (402, QuotaExceededError),
        (403, ForbiddenError),
        (404, NotFoundError),
        (409, ConflictError),
        (422, ValidationError),
        (429, RateLimitedError),
        (503, ServerError),
        (418, AgentSDKError),
    ],
)
def test_error_from_response_maps_status_fallbacks(
    status_code: int, expected_cls: type[AgentSDKError]
) -> None:
    err = error_from_response(status_code, None, "fallback")
    assert isinstance(err, expected_cls)
    assert err.status_code == status_code
    assert err.message == "fallback"
    assert err.retryable is (status_code in {429, 502, 503, 504})
