"""Unit tests for `packages.db.repositories.share_repo`."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.share_repo import ShareRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_share_repo_resolve_revoke_and_expiry() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            u = await users.upsert_from_oauth(
                provider="google",
                subject="share-1",
                email="share@example.com",
                name="Sharer",
            )
            tasks = TaskRepository(session)
            t = await tasks.create(user_id=u.id, title="Shared", prompt="Show")

            repo = ShareRepository(session)
            link = await repo.create(
                task_id=t.id,
                token_hash="tokhash1" + "0" * 56,
                created_by=u.id,
                expires_at=utc_now() + timedelta(hours=1),
            )
            assert await repo.resolve(link.token_hash) is not None

            assert await repo.revoke(link.id, created_by=u.id) is True
            assert await repo.resolve(link.token_hash) is None

            expired = await repo.create(
                task_id=t.id,
                token_hash="tokhash2" + "0" * 56,
                created_by=u.id,
                expires_at=utc_now() - timedelta(minutes=1),
            )
            assert await repo.resolve(expired.token_hash) is None
            await session.commit()
    finally:
        await close_engine(engine)
