"""Connector and MCP error hierarchy mapped to platform ErrorCodes.

Callers: packages/connectors/*, MCP client, and connector tool handlers.
Constraints: Every error carries retryable flag and optional retry_after_s.
"""

from __future__ import annotations

from typing import Any

from packages.contracts.errors import AppError, ErrorCode


class ConnectorError(AppError):
    """Base error for all external connector and MCP failures."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        retry_after_s: float | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged = dict(details or {})
        if retry_after_s is not None:
            merged["retry_after_s"] = retry_after_s
        super().__init__(code, message, details=merged, retryable=retryable)
        self.retry_after_s = retry_after_s


class AuthRequiredError(ConnectorError):
    """Raised when no linked active account exists for a connector."""

    def __init__(self, connector_id: str, authorize_url: str | None = None) -> None:
        details: dict[str, Any] = {"connector_id": connector_id}
        if authorize_url:
            details["authorize_url"] = authorize_url
        super().__init__(
            ErrorCode.CONNECTOR_AUTH_REQUIRED,
            f"Authentication required for connector '{connector_id}'",
            retryable=False,
            details=details,
        )


class TokenExpiredError(ConnectorError):
    """Raised when an OAuth token is expired and refresh failed."""

    def __init__(self, connector_id: str, account_id: str | None = None) -> None:
        details: dict[str, Any] = {"connector_id": connector_id}
        if account_id:
            details["account_id"] = account_id
        super().__init__(
            ErrorCode.CONNECTOR_TOKEN_EXPIRED,
            f"Connector token expired for '{connector_id}'",
            retryable=False,
            details=details,
        )


class ScopeInsufficientError(ConnectorError):
    """Raised when the linked account lacks required OAuth scopes."""

    def __init__(
        self, connector_id: str, missing_scopes: set[str] | frozenset[str]
    ) -> None:
        super().__init__(
            ErrorCode.CONNECTOR_SCOPE_INSUFFICIENT,
            f"Insufficient scopes for '{connector_id}': {sorted(missing_scopes)}",
            retryable=False,
            details={
                "connector_id": connector_id,
                "missing_scopes": sorted(missing_scopes),
            },
        )


class RateLimitedError(ConnectorError):
    """Raised when a provider or local rate limiter throttles requests."""

    def __init__(
        self, connector_id: str, *, retry_after_s: float | None = None
    ) -> None:
        super().__init__(
            ErrorCode.CONNECTOR_RATE_LIMITED,
            f"Rate limited by connector '{connector_id}'",
            retryable=True,
            retry_after_s=retry_after_s,
            details={"connector_id": connector_id},
        )


class NotFoundError(ConnectorError):
    """Raised when a remote connector resource does not exist."""

    def __init__(self, connector_id: str, resource: str) -> None:
        super().__init__(
            ErrorCode.NOT_FOUND_FILE,
            f"Resource '{resource}' not found in '{connector_id}'",
            retryable=False,
            details={"connector_id": connector_id, "resource": resource},
        )


class ProviderDownError(ConnectorError):
    """Raised when an upstream provider returns 5xx or times out."""

    def __init__(self, connector_id: str, status_code: int | None = None) -> None:
        super().__init__(
            ErrorCode.CONNECTOR_PROVIDER_DOWN,
            f"Upstream provider '{connector_id}' unavailable",
            retryable=True,
            details={"connector_id": connector_id, "status_code": status_code},
        )


__all__ = [
    "AuthRequiredError",
    "ConnectorError",
    "NotFoundError",
    "ProviderDownError",
    "RateLimitedError",
    "ScopeInsufficientError",
    "TokenExpiredError",
]
