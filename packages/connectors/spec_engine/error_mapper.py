"""HTTP and provider error mapping to ConnectorError hierarchy.

Callers: SpecConnector tool execution, fixture_runner.
Constraints: Maps 401/403/404/429/5xx accurately and supports spec overrides.
"""

from __future__ import annotations

from typing import Any

from packages.connectors.errors import (
    AuthRequiredError,
    ConnectorError,
    NotFoundError,
    ProviderDownError,
    RateLimitedError,
    ScopeInsufficientError,
    TokenExpiredError,
)
from packages.connectors.spec_engine.schema import SpecErrorMapping
from packages.contracts.errors import ErrorCode


def _parse_retry_after(headers: dict[str, str]) -> float | None:
    for k, v in headers.items():
        if k.lower() == "retry-after":
            try:
                return max(0.0, float(v.strip()))
            except ValueError:
                return None
    return None


def _extract_provider_message(
    body: Any, mapping: SpecErrorMapping | None
) -> str | None:
    if not isinstance(body, dict) or mapping is None:
        return None
    if mapping.message_field and mapping.message_field in body:
        return str(body[mapping.message_field])
    if mapping.error_field and mapping.error_field in body:
        return str(body[mapping.error_field])
    return None


def map_http_error(
    *,
    connector_id: str,
    status_code: int,
    headers: dict[str, str] | None = None,
    body: Any = None,
    mapping: SpecErrorMapping | None = None,
    resource: str = "",
) -> ConnectorError:
    """Map an HTTP error response into the ConnectorError hierarchy."""
    norm_headers = headers or {}
    if mapping and status_code in mapping.status_codes:
        mapped_kind = mapping.status_codes[status_code].lower()
        if mapped_kind == "token_expired":
            return TokenExpiredError(connector_id)
        if mapped_kind == "auth_required":
            return AuthRequiredError(connector_id)
        if mapped_kind == "rate_limited":
            return RateLimitedError(
                connector_id, retry_after_s=_parse_retry_after(norm_headers)
            )
        if mapped_kind == "not_found":
            return NotFoundError(connector_id, resource or "resource")

    if status_code == 401:
        detail = _extract_provider_message(body, mapping) or ""
        if "expired" in detail.lower():
            return TokenExpiredError(connector_id)
        return AuthRequiredError(connector_id)

    if status_code == 403:
        return ScopeInsufficientError(connector_id, frozenset())

    if status_code == 404:
        return NotFoundError(connector_id, resource or "resource")

    if status_code == 429:
        return RateLimitedError(
            connector_id, retry_after_s=_parse_retry_after(norm_headers)
        )

    if status_code >= 500:
        return ProviderDownError(connector_id, status_code=status_code)

    msg = _extract_provider_message(body, mapping) or (
        f"Connector '{connector_id}' returned HTTP {status_code}"
    )
    return ConnectorError(
        ErrorCode.VALIDATION_ERROR,
        msg,
        retryable=False,
        details={"connector_id": connector_id, "status_code": status_code},
    )


__all__ = ["map_http_error"]
