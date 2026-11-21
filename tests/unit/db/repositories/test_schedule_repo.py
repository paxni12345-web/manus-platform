"""Unit tests for `packages.db.repositories.schedule_repo`."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.schedule_repo import ScheduleRepository


@pytest.mark.asyncio
async def test_schedule_repo_due_cas_advance_and_pause_resume() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = ScheduleRepository(session)
            now = utc_now()
            due_at = now - timedelta(minutes=1)
            sched = await repo.create(
                owner_type="user",
                owner_id="01JUSR00000000000000000001",
                kind="cron",
                expr="0 * * * *",
                prompt="Run hourly check",
                next_run_at=due_at,
            )

            due_list = await repo.due(now=now, limit=10)
            assert [s.id for s in due_list] == [sched.id]

            next_at = now + timedelta(hours=1)
            assert (
                await repo.advance_next_run(
                    sched.id,
                    expected_next_run_at=due_at,
                    new_next_run_at=next_at,
                )
                is True
            )
            assert (
                await repo.advance_next_run(
                    sched.id,
                    expected_next_run_at=due_at,
                    new_next_run_at=next_at + timedelta(hours=1),
                )
                is False
            )

            assert await repo.pause(sched.id) is True
            assert await repo.due(now=next_at + timedelta(minutes=5)) == []
            assert await repo.resume(sched.id, next_run_at=now) is True
            assert len(await repo.due(now=now + timedelta(seconds=1))) == 1
            await session.commit()
    finally:
        await close_engine(engine)
