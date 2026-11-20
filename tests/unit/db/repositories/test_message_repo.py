"""Unit tests for `packages.db.repositories.message_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Verifies chronological ordering across appended conversation turns.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.message import Role
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.message_repo import MessageRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_message_repo_preserves_chronological_order() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        t0 = datetime(2026, 2, 1, 10, 0, tzinfo=UTC)
        async with factory() as session:
            u = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="sub-msg",
                email="msg@example.com",
                name="Msg",
            )
            task = await TaskRepository(session).create(
                user_id=u.id, title="Chat", prompt="Hello"
            )
            repo = MessageRepository(session)
            await repo.append(
                task_id=task.id,
                role=Role.assistant,
                content="Second",
                created_at=t0 + timedelta(seconds=10),
            )
            await repo.append(
                task_id=task.id,
                role=Role.user,
                content="First",
                created_at=t0,
            )
            await repo.append(
                task_id=task.id,
                role=Role.user,
                content="Third",
                created_at=t0 + timedelta(seconds=20),
            )
            await session.commit()

            ordered = await repo.list_for_task(task.id)
            assert [m.content for m in ordered] == ["First", "Second", "Third"]

            page = await repo.list_paginated_for_task(task.id, limit=2)
            assert [m.content for m in page.items] == ["First", "Second"]
            assert page.has_more is True
    finally:
        await close_engine(engine)
