"""Unit tests for `packages.db.repositories.sandbox_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Uses SQLite; covers lifecycle, warm pool claim, TTL expiry, and snapshots.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.sandbox import SandboxStatus
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_sandbox_repo_lifecycle_warm_claim_and_expiry() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            user = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="sb-sub",
                email="sb@example.com",
                name="Sandbox Owner",
            )
            task = await TaskRepository(session).create(
                user_id=user.id,
                title="Sandbox task",
                prompt="Run command",
            )
            repo = SandboxRepository(session)
            now = utc_now()

            warm = await repo.create(
                external_id="ext-warm-1",
                provider="docker",
                status=SandboxStatus.ready,
                endpoint="http://127.0.0.1:9001",
                expires_at=now + timedelta(minutes=30),
            )
            expired = await repo.create(
                external_id="ext-expired-1",
                provider="docker",
                status=SandboxStatus.idle,
                expires_at=now - timedelta(minutes=5),
            )
            stopped_expired = await repo.create(
                external_id="ext-stopped-1",
                provider="docker",
                status=SandboxStatus.stopped,
                expires_at=now - timedelta(minutes=10),
            )
            await session.commit()

            claimed = await repo.claim_warm(task.id, provider="docker")
            assert claimed is not None
            assert claimed.id == warm.id
            assert claimed.status == SandboxStatus.busy.value
            assert claimed.task_id == task.id

            by_task = await repo.get_by_task(task.id)
            assert by_task is not None and by_task.id == warm.id

            snapped = await repo.attach_snapshot(warm.id, "s3://snaps/warm-1.tar.zst")
            assert (
                snapped is not None
                and snapped.snapshot_key == "s3://snaps/warm-1.tar.zst"
            )

            due_active = await repo.find_expired(now=now)
            assert [s.id for s in due_active] == [expired.id]

            due_all = await repo.find_expired(now=now, include_stopped=True)
            assert {s.id for s in due_all} == {expired.id, stopped_expired.id}

            stopped = await repo.set_status(warm.id, SandboxStatus.stopped)
            assert stopped is not None and stopped.status == SandboxStatus.stopped.value
            assert await repo.claim_warm(task.id, provider="docker") is None
            await session.commit()
    finally:
        await close_engine(engine)
