"""Unit tests for `packages.db.repositories.event_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Verifies 50 concurrent appends allocate contiguous 1..50 seqs & list_since.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from packages.contracts.events.base import EventType
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.event_repo import EventRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_event_repo_50_concurrent_appends_and_list_since(tmp_path: Path) -> None:
    db_path = tmp_path / "events_concurrent.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            u = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="sub-evt",
                email="evt@example.com",
                name="Evt",
            )
            task = await TaskRepository(session).create(
                user_id=u.id, title="Events", prompt="Stream"
            )
            task_id = task.id
            await session.commit()

        async def _append_one(idx: int) -> int:
            async with factory() as sess:
                ev = await EventRepository(sess).append(
                    task_id=task_id,
                    event_type=EventType.thought,
                    payload={"idx": idx},
                )
                await sess.commit()
                return ev.seq

        seqs = await asyncio.gather(*(_append_one(i) for i in range(50)))
        assert sorted(seqs) == list(range(1, 51))

        async with factory() as sess:
            repo = EventRepository(sess)
            assert await repo.get_latest_seq(task_id) == 50
            tail = await repo.list_since(task_id, since_seq=45)
            assert [e.seq for e in tail] == [46, 47, 48, 49, 50]
    finally:
        await close_engine(engine)
