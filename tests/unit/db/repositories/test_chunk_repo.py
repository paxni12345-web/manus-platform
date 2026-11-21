"""Unit tests for `packages.db.repositories.chunk_repo`."""

from __future__ import annotations

import pytest

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.chunk_repo import ChunkRepository
from packages.db.repositories.memory_repo import MemoryRepository


@pytest.mark.asyncio
async def test_chunk_repo_vector_and_keyword_search_isolated_by_owner() -> None:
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
                scope="user", owner_id=u1, kind="fact", text="U1 item"
            )
            m2 = await mem.add_item(
                scope="user", owner_id=u2, kind="fact", text="U2 item"
            )

            await chunks.bulk_insert(
                [
                    {
                        "owner_id": u1,
                        "item_id": m1.id,
                        "ordinal": 0,
                        "text": "Quarterly revenue report",
                        "embedding": [1.0, 0.0, 0.0],
                    },
                    {
                        "owner_id": u1,
                        "item_id": m1.id,
                        "ordinal": 1,
                        "text": "Unrelated memo",
                        "embedding": [0.0, 1.0, 0.0],
                    },
                    {
                        "owner_id": u2,
                        "item_id": m2.id,
                        "ordinal": 0,
                        "text": "Quarterly revenue secret for U2",
                        "embedding": [1.0, 0.0, 0.0],
                    },
                ]
            )

            vec_hits = await chunks.vector_search(
                owner_id=u1, query_embedding=[1.0, 0.0, 0.0], k=5
            )
            assert len(vec_hits) == 2
            assert all(h.chunk.owner_id == u1 for h in vec_hits)
            assert vec_hits[0].chunk.text == "Quarterly revenue report"
            assert vec_hits[0].score > vec_hits[1].score

            kw_hits = await chunks.keyword_search(
                owner_id=u1, query="quarterly revenue", k=5
            )
            assert len(kw_hits) == 1
            assert kw_hits[0].chunk.owner_id == u1
            await session.commit()
    finally:
        await close_engine(engine)
