"""Unit tests for `packages.connectors.errors`."""

from __future__ import annotations

from packages.connectors.errors import (
    AuthRequiredError,
    ProviderDownError,
    RateLimitedError,
    ScopeInsufficientError,
    TokenExpiredError,
)
from packages.contracts.errors import ErrorCode


def test_connector_error_retryable_mapping() -> None:
    assert AuthRequiredError("gmail").retryable is False
    assert AuthRequiredError("gmail").code == ErrorCode.CONNECTOR_AUTH_REQUIRED
    assert TokenExpiredError("gmail").retryable is False
    assert ScopeInsufficientError("gmail", {"gmail.send"}).retryable is False

    rl = RateLimitedError("slack", retry_after_s=12.0)
    assert rl.retryable is True
    assert rl.retry_after_s == 12.0
    assert rl.code == ErrorCode.CONNECTOR_RATE_LIMITED

    down = ProviderDownError("github", status_code=503)
    assert down.retryable is True
    assert down.code == ErrorCode.CONNECTOR_PROVIDER_DOWN
