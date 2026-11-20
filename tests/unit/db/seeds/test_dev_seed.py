"""Unit tests for `packages.db.seeds.dev_seed`.

Callers: Pytest B03 unit test suite.
Constraints: Runs seed_dev and CLI main() on SQLite twice to prove strict idempotency.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import (
    ApiKeyModel,
    Base,
    EventModel,
    MessageModel,
    TaskModel,
    UserModel,
)
from packages.db.seeds.dev_seed import (
    DEV_API_KEY_PREFIX,
    DEV_SAMPLE_TASK_ID,
    DEV_USER_EMAIL,
    DEV_USER_ID,
    main,
    seed_dev,
)
from packages.db.unit_of_work import UnitOfWork


@pytest.mark.asyncio
async def test_dev_seed_is_idempotent_across_repeated_runs(tmp_path: Path) -> None:
    db_path = tmp_path / "dev_seed.db"
    url = f"sqlite+aiosqlite:///{db_path}"
    engine = create_db_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with UnitOfWork(factory) as uow:
            first = await seed_dev(uow)
        assert first.user_id == DEV_USER_ID
        assert first.task_id == DEV_SAMPLE_TASK_ID
        assert first.events_seeded == 4

        async with UnitOfWork(factory) as uow:
            second = await seed_dev(uow)
        assert second.user_id == DEV_USER_ID
        assert second.task_id == DEV_SAMPLE_TASK_ID
        assert second.events_seeded == 0

        await main(url)

        async with factory() as session:
            user_count = await session.scalar(
                select(func.count()).select_from(UserModel)
            )
            key_count = await session.scalar(
                select(func.count()).select_from(ApiKeyModel)
            )
            task_count = await session.scalar(
                select(func.count()).select_from(TaskModel)
            )
            msg_count = await session.scalar(
                select(func.count()).select_from(MessageModel)
            )
            event_count = await session.scalar(
                select(func.count()).select_from(EventModel)
            )
            seeded_user = await session.get(UserModel, DEV_USER_ID)
            seeded_key = await session.scalar(
                select(ApiKeyModel).where(ApiKeyModel.prefix == DEV_API_KEY_PREFIX)
            )

        assert user_count == 1
        assert key_count == 1
        assert task_count == 1
        assert msg_count == 2
        assert event_count == 4
        assert seeded_user is not None and seeded_user.email == DEV_USER_EMAIL
        assert seeded_key is not None
    finally:
        await close_engine(engine)
