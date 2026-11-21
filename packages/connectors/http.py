"""Shared connector HTTP client with timeouts, retries, and secret redaction.

Callers: Individual SaaS connector clients (gmail, slack, github, etc.).
Constraints: Retries only idempotent methods; redacts Authorization in logs.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Final

import httpx

from packages.connectors.errors import ProviderDownError, RateLimitedError

_IDEMPOTENT_METHODS: Final[frozenset[str]] = frozenset({"GET", "HEAD", "OPTIONS"})
_RETRYABLE_STATUSES: Final[frozenset[int]] = frozenset({429, 502, 503, 504})
logger = logging.getLogger(__name__)


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    """Return a copy of headers with sensitive auth tokens masked."""
    masked: dict[str, str] = {}
    for k, v in headers.items():
        if k.lower() in {"authorization", "x-api-key", "cookie"}:
            masked[k] = "[REDACTED]"
        else:
            masked[k] = v
    return masked


class ConnectorHttpClient:
    """Shared async HTTP client for external connector APIs."""

    def __init__(
        self,
        *,
        connector_id: str,
        client: httpx.AsyncClient | None = None,
        timeout_s: float = 20.0,
        max_retries: int = 2,
        max_response_bytes: int = 10 * 1024 * 1024,
    ) -> None:
        self._connector_id = connector_id
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=timeout_s)
        self._max_retries = max_retries
        self._max_response_bytes = max_response_bytes

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        data: Any = None,
    ) -> httpx.Response:
        """Execute an HTTP request with idempotent retries and size bounds."""
        upper = method.upper()
        attempts = (self._max_retries + 1) if upper in _IDEMPOTENT_METHODS else 1
        last_exc: Exception | None = None

        for attempt in range(attempts):
            try:
                resp = await self._client.request(
                    upper,
                    url,
                    headers=headers,
                    params=params,
                    json=json_body,
                    data=data,
                )
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.05 * (attempt + 1))
                    continue
                raise ProviderDownError(self._connector_id) from exc

            if len(resp.content) > self._max_response_bytes:
                raise ProviderDownError(
                    self._connector_id, status_code=resp.status_code
                )

            if resp.status_code in _RETRYABLE_STATUSES and attempt + 1 < attempts:
                logger.warning(
                    "connector_http_retry connector=%s method=%s status=%s headers=%s",
                    self._connector_id,
                    upper,
                    resp.status_code,
                    redact_headers(headers or {}),
                )
                await asyncio.sleep(0.05 * (attempt + 1))
                continue

            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After")
                retry_s = (
                    float(retry_after)
                    if retry_after and retry_after.isdigit()
                    else None
                )
                raise RateLimitedError(self._connector_id, retry_after_s=retry_s)

            if resp.status_code >= 500:
                raise ProviderDownError(
                    self._connector_id, status_code=resp.status_code
                )

            return resp

        raise ProviderDownError(self._connector_id) from last_exc

    async def aclose(self) -> None:
        """Close the underlying AsyncClient if owned by this wrapper."""
        if self._owns_client:
            await self._client.aclose()


__all__ = ["ConnectorHttpClient", "redact_headers"]
