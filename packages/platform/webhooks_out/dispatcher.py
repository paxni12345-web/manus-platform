"""Async SSRF-guarded outbound webhook dispatcher with retries and DLQ.

Callers: webhook_dispatch_worker and notifications webhook channel.
Constraints: Validates target URL via ssrf_guard; auto-disables on max failures.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import httpx

from packages.contracts.webhook_out import DeliveryStatus
from packages.platform.webhooks_out.events import PublicWebhookPayload
from packages.platform.webhooks_out.signer import sign_webhook
from packages.security.ssrf_guard import validate_url

RETRY_BACKOFF_SECONDS: Final[tuple[int, ...]] = (5, 30, 120, 600, 3600)


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    """Outcome of a single outbound webhook dispatch attempt."""

    status: DeliveryStatus
    response_code: int | None = None
    next_retry_delay_s: int | None = None
    disable_endpoint: bool = False


class WebhookDispatcher:
    """Dispatches signed webhooks with SSRF guard and exponential retry schedule."""

    def __init__(
        self,
        *,
        client: httpx.AsyncClient | None = None,
        max_attempts: int = 5,
        timeout_s: float = 10.0,
    ) -> None:
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=timeout_s)
        self._max_attempts = max_attempts

    async def dispatch(
        self,
        *,
        url: str,
        secret: str,
        payload: PublicWebhookPayload,
        attempt: int = 1,
    ) -> DeliveryResult:
        """Validate URL via SSRF guard, sign payload, and POST to destination."""
        validate_url(url)
        body = payload.model_dump_json().encode("utf-8")
        sig_header, _ = sign_webhook(secret=secret, payload_bytes=body)
        headers = {
            "Content-Type": "application/json",
            "X-Manus-Signature": sig_header,
            "X-Manus-Event": payload.event_type,
            "X-Manus-Delivery": payload.event_id,
        }
        try:
            resp = await self._client.post(url, content=body, headers=headers)
            if 200 <= resp.status_code < 300:
                return DeliveryResult(
                    status=DeliveryStatus.delivered, response_code=resp.status_code
                )
            code: int | None = resp.status_code
        except httpx.HTTPError:
            code = None

        if attempt >= self._max_attempts:
            return DeliveryResult(
                status=DeliveryStatus.dead_letter,
                response_code=code,
                disable_endpoint=True,
            )
        idx = min(max(0, attempt - 1), len(RETRY_BACKOFF_SECONDS) - 1)
        return DeliveryResult(
            status=DeliveryStatus.failed,
            response_code=code,
            next_retry_delay_s=RETRY_BACKOFF_SECONDS[idx],
        )

    async def aclose(self) -> None:
        """Close the owned AsyncClient."""
        if self._owns_client:
            await self._client.aclose()


__all__ = ["DeliveryResult", "RETRY_BACKOFF_SECONDS", "WebhookDispatcher"]
