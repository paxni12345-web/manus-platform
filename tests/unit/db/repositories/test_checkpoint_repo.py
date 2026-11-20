"""Unit tests for `packages.db.repositories.checkpoint_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Verifies load_latest ordering and prune keeping last N checkpoints.
"""

from __future__ import annotations

import pytest

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.checkpoint_repo import CheckpointRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_checkpoint_repo_load_latest_and_prune() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            u = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="sub-ckpt",
                email="ckpt@example.com",
                name="Ckpt",
            )
            task = await TaskRepository(session).create(
                user_id=u.id, title="Ckpt", prompt="Run"
            )
            repo = CheckpointRepository(session)
            for seq in (1, 2, 3, 4, 5):
                await repo.save(
                    task_id=task.id,
                    step_seq=seq,
                    state={"step": seq},
                )
            await repo.save(task_id=task.id, step_seq=5, state={"step": 5, "v": 2})

            latest = await repo.load_latest(task.id)
            assert latest is not None
            assert latest.step_seq == 5
            assert latest.state == {"step": 5, "v": 2}

            deleted = await repo.prune(task.id, keep_last=2)
            assert deleted == 3
            assert await repo.load_by_seq(task.id, 1) is None
            assert await repo.load_by_seq(task.id, 4) is not None
            assert await repo.load_by_seq(task.id, 5) is not None
            await session.commit()
    finally:
        await close_engine(engine)
