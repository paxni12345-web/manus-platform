"""Unit tests for `packages.db.repositories.takeover_repo`."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.takeover import TakeoverState
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.takeover_repo import TakeoverRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_takeover_repo_state_transitions_and_expiry() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            u = await users.upsert_from_oauth(
                provider="google",
                subject="takeover-1",
                email="takeover@example.com",
                name="Operator",
            )
            tasks = TaskRepository(session)
            t = await tasks.create(user_id=u.id, title="Login", prompt="Sign in")

            repo = TakeoverRepository(session)
            s1 = await repo.request(task_id=t.id, reason="captcha")
            assert s1.state == TakeoverState.requested.value

            s1 = await repo.activate(s1.id, by_user=u.id)
            assert s1.state == TakeoverState.active.value

            with pytest.raises(AppError) as exc_info:
                await repo.activate(s1.id, by_user=u.id)
            assert exc_info.value.code == ErrorCode.TAKEOVER_CONFLICT

            s1 = await repo.release(s1.id, by_user=u.id)
            assert s1.state == TakeoverState.released.value

            old = await repo.request(
                task_id=t.id,
                reason="2fa",
                requested_at=utc_now() - timedelta(minutes=30),
            )
            assert await repo.expire_due(cutoff=utc_now() - timedelta(minutes=10)) == 1
            await session.refresh(old)
            refreshed = await repo.get(old.id)
            assert (
                refreshed is not None and refreshed.state == TakeoverState.expired.value
            )
            await session.commit()
    finally:
        await close_engine(engine)
