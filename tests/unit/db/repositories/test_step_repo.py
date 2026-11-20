"""Unit tests for `packages.db.repositories.step_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Verifies idempotency_key deduplication, finish stats, and Decimal cost.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.step import StepStatus
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.step_repo import StepRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_step_repo_idempotent_key_returns_existing_and_finishes() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            u = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="sub-step",
                email="step@example.com",
                name="Step",
            )
            task = await TaskRepository(session).create(
                user_id=u.id, title="Steps", prompt="Run"
            )
            repo = StepRepository(session)
            s1 = await repo.create(
                task_id=task.id,
                seq=1,
                tool="shell_exec",
                args={"command": "ls"},
                idempotency_key="step-1-key",
            )
            s_dup = await repo.create(
                task_id=task.id,
                seq=2,
                tool="shell_exec",
                args={"command": "pwd"},
                idempotency_key="step-1-key",
            )
            assert s_dup.id == s1.id
            assert s_dup.seq == 1

            finished = await repo.finish(
                s1.id,
                status=StepStatus.completed,
                result_ref="tool-results/ref.json",
                duration_ms=125,
                tokens_in=50,
                tokens_out=25,
                cost_usd=Decimal("0.002500"),
            )
            assert finished.status == StepStatus.completed.value
            assert finished.cost_usd == Decimal("0.002500")
            assert len(await repo.list_by_task(task.id)) == 1
            await session.commit()
    finally:
        await close_engine(engine)
