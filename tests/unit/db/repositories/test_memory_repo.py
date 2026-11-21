"""Unit tests for `packages.db.repositories.memory_repo`."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.chunk_repo import ChunkRepository
from packages.db.repositories.memory_repo import MemoryRepository


@pytest.mark.asyncio
async def test_memory_repo_owner_isolation_expiry_and_hard_delete() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            mem = MemoryRepository(session)
            chunks = ChunkRepository(session)

            u1 = "01JUSR00000000000000000001"
            u2 = "01JUSR00000000000000000002"
            m1 = await mem.add_item(
                scope="user", owner_id=u1, kind="fact", text="Likes Python"
            )
            await mem.add_item(
                scope="user",
                owner_id=u1,
                kind="fact",
                text="Expired note",
                expires_at=utc_now() - timedelta(minutes=5),
            )
            await mem.add_item(
                scope="user", owner_id=u2, kind="fact", text="Bob secret"
            )
            await chunks.bulk_insert(
                [
                    {
                        "owner_id": u1,
                        "item_id": m1.id,
                        "ordinal": 0,
                        "text": "Likes Python",
                    }
                ]
            )

            u1_items = await mem.search_by_filters(scope="user", owner_id=u1)
            assert [i.id for i in u1_items] == [m1.id]

            expired_count = await mem.expire_due()
            assert expired_count == 1

            assert await mem.hard_delete(m1.id, owner_id=u2) is False
            assert await mem.hard_delete(m1.id, owner_id=u1) is True
            assert await chunks.keyword_search(owner_id=u1, query="Python") == []
            await session.commit()
    finally:
        await close_engine(engine)
