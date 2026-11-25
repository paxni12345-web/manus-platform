"""Tests for orphaned resource reaper."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.sandbox.ext2.pools.reaper import OrphanResource, PoolReaper


def test_orphaned_machine_reaped_within_ttl() -> None:
    t0 = datetime(2026, 1, 1, 8, 0, 0, tzinfo=UTC)
    reaper = PoolReaper(orphan_ttl_seconds=60)
    orphan = OrphanResource(
        resource_id="vm-orphan",
        kind="sandbox",
        owner_task_id="dead-task",
        last_heartbeat_at=t0,
    )
    active = OrphanResource(
        resource_id="vm-live",
        kind="sandbox",
        owner_task_id="live-task",
        last_heartbeat_at=t0,
    )
    reaper.register(orphan)
    reaper.register(active)

    assert (
        reaper.sweep(
            active_task_ids={"live-task"},
            now=t0 + timedelta(seconds=30),
        )
        == []
    )
    reaped = reaper.sweep(
        active_task_ids={"live-task"},
        now=t0 + timedelta(seconds=61),
    )
    assert [r.resource_id for r in reaped] == ["vm-orphan"]
    assert orphan.terminated is True
    assert active.terminated is False
