"""Unit tests for `packages.db.unit_of_work`.

Callers: Pytest B03 unit test suite.
Constraints: Verifies commit on clean exit and full rollback on mid-tx error.
"""

from __future__ import annotations

import pytest

from packages.contracts.common import new_ulid
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.unit_of_work import UnitOfWork


@pytest.mark.asyncio
async def test_unit_of_work_commits_and_rolls_back_on_exception() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with UnitOfWork(factory) as uow:
            created = await uow.users.upsert_from_oauth(
                provider="google",
                subject="sub-uow-1",
                email="uow@example.com",
                name="UOW User",
            )
            uid = created.id

        async with UnitOfWork(factory) as uow:
            assert await uow.users.get(uid) is not None

        with pytest.raises(RuntimeError, match="mid-tx failure"):
            async with UnitOfWork(factory) as uow:
                await uow.tasks.create(
                    user_id=uid,
                    title="Rolled back task",
                    prompt="Should not persist",
                    task_id=new_ulid(),
                )
                raise RuntimeError("mid-tx failure")

        async with UnitOfWork(factory) as uow:
            page = await uow.tasks.list_by_user(uid)
            assert page.items == []
    finally:
        await close_engine(engine)
