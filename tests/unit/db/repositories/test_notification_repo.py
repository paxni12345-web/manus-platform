"""Unit tests for `packages.db.repositories.notification_repo`."""

from __future__ import annotations

import pytest

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.notification_repo import NotificationRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_notification_repo_dedupe_read_and_prefs() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            u = await users.upsert_from_oauth(
                provider="google",
                subject="notif-1",
                email="notif@example.com",
                name="Notif User",
            )
            repo = NotificationRepository(session)

            n1, created1 = await repo.enqueue(
                user_id=u.id,
                channel="in_app",
                template="task_done",
                payload={"task_id": "t1"},
                dedupe_key="task_done:t1",
            )
            n2, created2 = await repo.enqueue(
                user_id=u.id,
                channel="in_app",
                template="task_done",
                payload={"task_id": "t1"},
                dedupe_key="task_done:t1",
            )
            assert created1 is True
            assert created2 is False
            assert n1.id == n2.id

            assert len(await repo.list_unread(u.id)) == 1
            assert await repo.mark_read(n1.id, user_id=u.id) is True
            assert await repo.list_unread(u.id) == []

            prefs = await repo.put_prefs(
                user_id=u.id, matrix={"task_done": {"in_app": True, "email": False}}
            )
            assert prefs.matrix["task_done"]["in_app"] is True
            await session.commit()
    finally:
        await close_engine(engine)
