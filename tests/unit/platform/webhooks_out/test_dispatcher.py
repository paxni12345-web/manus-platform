"""Unit tests for `packages.platform.webhooks_out.dispatcher`."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.contracts.errors import AppError
from packages.contracts.webhook_out import DeliveryStatus
from packages.platform.webhooks_out.dispatcher import (
    RETRY_BACKOFF_SECONDS,
    WebhookDispatcher,
)
from packages.platform.webhooks_out.events import project_event


@pytest.mark.asyncio
@respx.mock
async def test_dispatcher_blocks_private_ip_and_schedules_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "packages.security.ssrf_guard.default_dns_resolver",
        lambda host, port: ("93.184.216.34",),
    )
    dispatcher = WebhookDispatcher(max_attempts=3)
    payload = project_event(
        event_id="ev-1",
        event_type="task.done",
        occurred_at="2026-11-22T00:00:00Z",
        data={"task_id": "t-1"},
    )
    try:
        with pytest.raises(AppError):
            await dispatcher.dispatch(
                url="https://127.0.0.1/hook", secret="s", payload=payload
            )

        respx.post("https://hooks.example.com/wh").mock(
            return_value=httpx.Response(500)
        )
        res1 = await dispatcher.dispatch(
            url="https://hooks.example.com/wh", secret="s", payload=payload, attempt=1
        )
        assert res1.status == DeliveryStatus.failed
        assert res1.next_retry_delay_s == RETRY_BACKOFF_SECONDS[0]

        res3 = await dispatcher.dispatch(
            url="https://hooks.example.com/wh", secret="s", payload=payload, attempt=3
        )
        assert res3.status == DeliveryStatus.dead_letter
        assert res3.disable_endpoint is True
    finally:
        await dispatcher.aclose()
