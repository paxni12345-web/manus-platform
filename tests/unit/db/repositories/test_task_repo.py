"""Unit tests for `packages.db.repositories.task_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Tests concurrent CAS transition race, stale detection, and Decimal spend.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError
from packages.contracts.task import TaskStatus
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_task_repo_concurrent_transitions_single_winner(tmp_path: Path) -> None:
    db_file = tmp_path / "task_cas.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            u = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="sub-task",
                email="task@example.com",
                name="Owner",
            )
            task = await TaskRepository(session).create(
                user_id=u.id,
                title="Run report",
                prompt="Generate report",
                budget_usd=Decimal("2.50"),
            )
            task_id = task.id
            user_id = u.id
            await session.commit()

        async def _try_claim() -> object | None:
            async with factory() as sess:
                res = await TaskRepository(sess).transition(
                    task_id, TaskStatus.queued, TaskStatus.running
                )
                await sess.commit()
                return res

        outcomes = await asyncio.gather(_try_claim(), _try_claim())
        winners = [o for o in outcomes if o is not None]
        assert len(winners) == 1

        async with factory() as sess:
            repo = TaskRepository(sess)
            assert await repo.get_for_user(task_id, "other-user") is None
            stale_before = utc_now() + timedelta(seconds=60)
            assert [t.id for t in await repo.find_stale_running(stale_before)] == [
                task_id
            ]
            assert await repo.count_active_by_user(user_id) == 1
            spent = await repo.add_spend(task_id, Decimal("0.125000"))
            assert spent == Decimal("0.125000")
            with pytest.raises(AppError):
                await repo.transition(task_id, TaskStatus.done, TaskStatus.running)
            await sess.commit()
    finally:
        await close_engine(engine)
