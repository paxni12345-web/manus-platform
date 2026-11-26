"""Integration test: SIEM delivery across outage, recovery, and DLQ."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem.base import HttpSiemExporter
from packages.enterprise.siem.delivery import SiemDeliveryQueue
from packages.enterprise.siem.formats import SiemEvent


def _make_event(event_id: str) -> SiemEvent:
    return SiemEvent(
        event_id=event_id,
        org_id="org-siem",
        timestamp=datetime(2026, 11, 26, 12, 0, tzinfo=UTC),
        event_type="auth.login",
        severity="medium",
        actor_id="user-1",
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_siem_delivery_recovers_after_destination_outage_and_uses_dlq() -> None:
    destination_up = False
    received_batches: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if not destination_up:
            return httpx.Response(503, json={"error": "unavailable"})
        received_batches.append(request.content.decode("utf-8"))
        return httpx.Response(200, json={"accepted": True})

    cfg = SiemConfig(
        id="siem-1",
        org_id="org-siem",
        siem_type="splunk_hec",
        endpoint="https://siem.example.test/services/collector",
        secret_ref="sec_siem_1",
    )
    exporter = HttpSiemExporter(
        cfg, max_retries=1, transport=httpx.MockTransport(handler)
    )
    queue = SiemDeliveryQueue(max_queue_size=10, batch_size=2, max_delivery_attempts=2)
    queue.enqueue(_make_event("ev-1"))
    queue.enqueue(_make_event("ev-2"))

    # First attempt while destination is down keeps events queued
    assert await queue.flush_once(exporter) == 0
    assert queue.stats().queued == 2
    assert queue.stats().dead_lettered == 0

    # Destination recovers -> queued events are delivered
    destination_up = True
    assert await queue.drain(exporter) == 2
    assert queue.stats().queued == 0
    assert queue.stats().delivered == 2
    assert len(received_batches) == 1

    # Persistent outage moves events to DLQ after max_delivery_attempts
    destination_up = False
    queue.enqueue(_make_event("ev-3"))
    assert await queue.flush_once(exporter) == 0
    assert await queue.flush_once(exporter) == 0
    assert queue.stats().queued == 0
    assert queue.stats().dead_lettered == 1
    assert [e.event_id for e in queue.dead_letter_queue] == ["ev-3"]
