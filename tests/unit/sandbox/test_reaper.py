"""Unit tests for SandboxReaper idle snapshot+stop, hard expiry, and orphan sweep.

Targets: packages/sandbox/reaper.py with FakeProvider and SQLite SandboxRepository.
Invariants: Orphan backend sandboxes deleted; 15m idle stopped; 4h hard deleted.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.config import Settings
from packages.config.limits import SANDBOX_HARD_TTL_SECONDS, SANDBOX_IDLE_TTL_SECONDS
from packages.contracts.sandbox import SandboxInfo, SandboxSpec, SandboxStatus
from packages.db.models.sandbox import SandboxModel
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.sandbox.providers.fake import FakeProvider
from packages.sandbox.reaper import SandboxReaper

pytestmark = pytest.mark.unit


async def test_reaper_idle_hard_ttl_and_orphan_sweep(
    test_settings: Settings, db_session: AsyncSession
) -> None:
    """Reaper stops idle sandboxes after snapshot, deletes 4h+, and drops orphans."""
    t0 = datetime.now(UTC)
    clock = [t0]
    provider = FakeProvider(settings=test_settings)
    repo = SandboxRepository(db_session)
    snapshotted: list[str] = []

    async def _snapshot(info: SandboxInfo) -> str:
        snapshotted.append(str(info.id))
        return f"snapshots/{info.id}/workspace.tar.zst"

    reaper = SandboxReaper(
        provider=provider,
        settings=test_settings,
        lease_store=repo,
        snapshot_fn=_snapshot,
        clock=lambda: clock[0],
        orphan_grace_seconds=0.0,
    )
    spec = SandboxSpec(image="manus-sandbox:test")
    try:
        fresh = await provider.create("task_fresh", spec)
        await repo.create(
            sandbox_id=str(fresh.id),
            task_id="task_fresh",
            provider="fake",
            external_id=fresh.external_id,
            status=SandboxStatus.ready,
            endpoint=fresh.endpoint,
            expires_at=t0 + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )

        idle = await provider.create("task_idle", spec)
        await repo.create(
            sandbox_id=str(idle.id),
            task_id="task_idle",
            provider="fake",
            external_id=idle.external_id,
            status=SandboxStatus.idle,
            endpoint=idle.endpoint,
            expires_at=t0 + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )

        hard = await provider.create("task_hard", spec)
        await repo.create(
            sandbox_id=str(hard.id),
            task_id="task_hard",
            provider="fake",
            external_id=hard.external_id,
            status=SandboxStatus.busy,
            endpoint=hard.endpoint,
            expires_at=t0 + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )

        orphan = await provider.create("orphan_untracked", spec)

        # Backdate idle sandbox activity past 15m and hard sandbox past 4h.
        now_advance = t0 + timedelta(seconds=60)
        clock[0] = now_advance
        await db_session.execute(
            update(SandboxModel)
            .where(SandboxModel.id == str(idle.id))
            .values(
                last_activity_at=now_advance
                - timedelta(seconds=SANDBOX_IDLE_TTL_SECONDS + 5)
            )
        )
        old_created = now_advance - timedelta(seconds=SANDBOX_HARD_TTL_SECONDS + 30)
        await db_session.execute(
            update(SandboxModel)
            .where(SandboxModel.id == str(hard.id))
            .values(
                created_at=old_created, expires_at=now_advance - timedelta(seconds=1)
            )
        )
        await db_session.execute(
            update(SandboxModel)
            .where(SandboxModel.id == str(fresh.id))
            .values(last_activity_at=now_advance)
        )

        report = await reaper.run_once()
        assert report.errors == []
        assert report.idle_stopped == [str(idle.id)]
        assert report.hard_deleted == [str(hard.id)]
        assert report.orphans_deleted == [str(orphan.id)]
        assert snapshotted == [str(idle.id)]

        idle_row = await repo.get(str(idle.id))
        assert idle_row is not None
        assert idle_row.status == SandboxStatus.stopped.value
        assert idle_row.snapshot_key == f"snapshots/{idle.id}/workspace.tar.zst"

        hard_row = await repo.get(str(hard.id))
        assert hard_row is not None and hard_row.status == SandboxStatus.deleted.value

        remaining_ids = {str(s.id) for s in await provider.list()}
        assert str(fresh.id) in remaining_ids
        assert str(idle.id) in remaining_ids
        assert str(hard.id) not in remaining_ids
        assert str(orphan.id) not in remaining_ids
    finally:
        await reaper.stop()
        provider.cleanup_all()
