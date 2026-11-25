"""Unit tests for SiemWorker: retries on endpoint failure then dead-letters."""

from __future__ import annotations

from typing import Any

import pytest

from apps.worker.siem_worker import SiemWorker
from packages.contracts.enterprise import SiemConfig


@pytest.mark.asyncio
async def test_siem_worker_retries_and_dead_letters_on_outage() -> None:
    """Down SIEM endpoint triggers retries up to max_attempts then moves to DLQ."""
    seen_payloads: list[dict[str, Any]] = []

    async def failing_sender(_cfg: SiemConfig, payload: dict[str, Any]) -> None:
        seen_payloads.append(payload)
        raise ConnectionError("SIEM endpoint 503")

    cfg = SiemConfig(
        id="s-1",
        org_id="org-1",
        siem_type="splunk_hec",
        endpoint="https://splunk.example.com",
        secret_ref="siem://org-1/s-1/abc",
        redact_fields=["prompt", "secret"],
    )
    worker = SiemWorker(sender=failing_sender, max_attempts=3)
    worker.enqueue("evt-1", cfg, {"action": "login", "prompt": "secret prompt"})

    assert await worker.process_once() == 0
    assert len(worker.queue) == 1
    assert worker.dlq == []

    assert await worker.process_once() == 0
    assert len(worker.queue) == 1

    assert await worker.process_once() == 0
    assert worker.queue == []
    assert len(worker.dlq) == 1
    assert worker.dlq[0].attempts == 3
    assert seen_payloads[0]["prompt"] == "[REDACTED]"
