"""Unit tests for `packages.db.repositories.job_run_repo`."""

from __future__ import annotations

import pytest

from packages.contracts.common import utc_now
from packages.contracts.schedule import JobRunStatus
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.job_run_repo import JobRunRepository
from packages.db.repositories.schedule_repo import ScheduleRepository


@pytest.mark.asyncio
async def test_job_run_repo_record_fire_is_idempotent() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            sched_repo = ScheduleRepository(session)
            sched = await sched_repo.create(
                owner_type="user",
                owner_id="01JUSR00000000000000000001",
                kind="interval",
                expr="300",
                prompt="Ping",
            )
            runs = JobRunRepository(session)
            fired_at = utc_now()

            first, created1 = await runs.record_fire(
                schedule_id=sched.id, fired_at=fired_at
            )
            second, created2 = await runs.record_fire(
                schedule_id=sched.id, fired_at=fired_at
            )
            assert created1 is True
            assert created2 is False
            assert first.id == second.id

            assert (
                await runs.update_status(first.id, status=JobRunStatus.done.value)
                is True
            )
            hist = await runs.history(sched.id)
            assert len(hist) == 1
            assert hist[0].status == JobRunStatus.done.value
            await session.commit()
    finally:
        await close_engine(engine)
