"""Unit tests for `packages.platform.retention.jobs`."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.platform.retention.jobs import RetentionPurgeJob, RetentionRecord
from packages.platform.retention.legal_hold import LegalHoldRegistry


@pytest.mark.asyncio
async def test_retention_purge_job_skips_held_and_unexpired() -> None:
    now = utc_now()
    holds = LegalHoldRegistry()
    holds.place_hold("usr-held", reason="audit")
    deleted_ids: list[str] = []

    async def _delete_batch(batch: list[RetentionRecord]) -> int:
        deleted_ids.extend(r.record_id for r in batch)
        return len(batch)

    job = RetentionPurgeJob(
        legal_holds=holds, delete_batch_fn=_delete_batch, batch_size=2
    )
    summary = await job.run(
        [
            RetentionRecord("r1", "usr-1", "events", now - timedelta(days=2)),
            RetentionRecord("r2", "usr-held", "events", now - timedelta(days=2)),
            RetentionRecord("r3", "usr-2", "events", now + timedelta(days=2)),
        ],
        now=now,
    )
    assert summary == {"deleted": 1, "skipped_hold": 1, "skipped_unexpired": 1}
    assert deleted_ids == ["r1"]
