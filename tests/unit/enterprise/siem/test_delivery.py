"""Unit tests for SIEM delivery queue, retries, backpressure, and DLQ."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem import (
    BackpressureError,
    S3SyslogExporter,
    SiemDeliveryQueue,
    SiemEvent,
    SplunkHecExporter,
)


def _event(idx: int) -> SiemEvent:
    return SiemEvent(
        event_id=f"evt-{idx}",
        org_id="org-1",
        timestamp=datetime(2026, 5, 1, 10, idx, tzinfo=UTC),
        event_type="auth.login",
    )


async def test_no_event_loss_when_destination_temporarily_fails() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls <= 2:
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, json={"text": "Success"})

    cfg = SiemConfig(
        id="siem-1",
        org_id="org-1",
        siem_type="splunk_hec",
        endpoint="https://splunk.local/services/collector",
        secret_ref="vault://splunk",
    )
    exporter = SplunkHecExporter(
        cfg,
        secret_value="tok",
        max_retries=1,
        transport=httpx.MockTransport(handler),
    )
    queue = SiemDeliveryQueue(max_queue_size=10, batch_size=2, max_delivery_attempts=4)
    queue.enqueue(_event(1))
    queue.enqueue(_event(2))

    assert await queue.flush_once(exporter) == 0
    assert await queue.flush_once(exporter) == 0
    assert queue.stats().queued == 2

    delivered = await queue.flush_once(exporter)
    assert delivered == 2
    assert queue.stats().delivered == 2
    assert queue.stats().queued == 0
    assert queue.stats().dead_lettered == 0


async def test_backpressure_and_dlq_after_max_attempts() -> None:
    def always_fail(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    cfg = SiemConfig(
        id="siem-1",
        org_id="org-1",
        siem_type="splunk_hec",
        endpoint="https://splunk.local/services/collector",
        secret_ref="vault://splunk",
    )
    exporter = SplunkHecExporter(
        cfg, max_retries=1, transport=httpx.MockTransport(always_fail)
    )
    queue = SiemDeliveryQueue(max_queue_size=2, batch_size=2, max_delivery_attempts=2)
    queue.enqueue(_event(1))
    queue.enqueue(_event(2))
    with pytest.raises(BackpressureError):
        queue.enqueue(_event(3))

    await queue.flush_once(exporter)
    await queue.flush_once(exporter)
    assert queue.stats().dead_lettered == 2
    assert len(queue.dead_letter_queue) == 2


async def test_s3_syslog_exporter_records_rfc5424_batches() -> None:
    cfg = SiemConfig(
        id="siem-s3",
        org_id="org-1",
        siem_type="s3_syslog",
        endpoint="s3://audit-bucket/logs",
        secret_ref="iam://role",
    )
    exporter = S3SyslogExporter(cfg)
    res = await exporter.send([_event(1)])
    assert res.accepted == 1
    assert "CEF:0|" in exporter.written_batches[0]
