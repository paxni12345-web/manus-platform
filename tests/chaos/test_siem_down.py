"""Chaos test: prolonged SIEM destination outage, backpressure, DLQ, recovery."""

from __future__ import annotations

import httpx
import pytest

from packages.contracts.common import utc_now
from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem.base import HttpSiemExporter
from packages.enterprise.siem.delivery import BackpressureError, SiemDeliveryQueue
from packages.enterprise.siem.formats import SiemEvent


def _make_event(idx: int) -> SiemEvent:
    return SiemEvent(
        event_id=f"evt-{idx}",
        org_id="org-chaos",
        timestamp=utc_now(),
        event_type="auth.login",
        severity="medium",
        actor_id="usr-1",
    )


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_siem_outage_triggers_dlq_backpressure_and_recovers() -> None:
    """Events survive SIEM outage via requeue/DLQ, enforce backpressure, and drain."""
    down = True

    def _handler(_request: httpx.Request) -> httpx.Response:
        if down:
            return httpx.Response(503, text="SIEM unavailable")
        return httpx.Response(200, json={"ok": True})

    cfg = SiemConfig(
        id="siem-1",
        org_id="org-chaos",
        siem_type="splunk_hec",
        endpoint="https://siem.example.test/hec",
        secret_ref="sec://siem-token",
    )
    exporter = HttpSiemExporter(
        cfg,
        max_retries=1,
        transport=httpx.MockTransport(_handler),
    )
    queue = SiemDeliveryQueue(max_queue_size=2, batch_size=2, max_delivery_attempts=2)

    queue.enqueue(_make_event(1))
    queue.enqueue(_make_event(2))
    with pytest.raises(BackpressureError):
        queue.enqueue(_make_event(3))

    assert await queue.flush_once(exporter) == 0
    assert queue.stats().queued == 2
    assert await queue.flush_once(exporter) == 0
    assert queue.stats().dead_lettered == 2
    assert len(queue.dead_letter_queue) == 2

    down = False
    recovered_evt = _make_event(4)
    queue.enqueue(recovered_evt)
    sent = await queue.drain(exporter)
    assert sent == 1
    assert queue.stats().delivered == 1
    assert queue.stats().queued == 0
