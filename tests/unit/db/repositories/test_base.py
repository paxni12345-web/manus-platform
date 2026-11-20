"""Unit tests for `packages.db.repositories.base`.

Callers: Pytest B03 unit test suite.
Constraints: Tests deterministic keyset pagination and malformed cursor rejection.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base, UserModel
from packages.db.repositories.base import BaseRepo, decode_cursor, encode_cursor


@pytest.mark.asyncio
async def test_base_repo_keyset_pagination_and_cursor_validation() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        base_time = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
        async with factory() as session:
            repo = BaseRepo(session, UserModel)
            users = [
                UserModel(
                    id=f"01ARZ3NDEKTSV4RRFFQ69G5F0{i}",
                    email=f"user{i}@example.com",
                    name=f"User {i}",
                    created_at=base_time + timedelta(seconds=i // 2),
                )
                for i in range(5)
            ]
            await repo.add_all(users)
            await session.commit()

            page1 = await repo.paginate(
                limit=2,
                order_column=UserModel.created_at,
                id_column=UserModel.id,
                descending=True,
            )
            assert len(page1.items) == 2
            assert page1.has_more is True
            assert page1.next_cursor is not None

            page2 = await repo.paginate(
                cursor=page1.next_cursor,
                limit=2,
                order_column=UserModel.created_at,
                id_column=UserModel.id,
                descending=True,
            )
            assert len(page2.items) == 2
            assert page2.has_more is True

            page3 = await repo.paginate(
                cursor=page2.next_cursor,
                limit=2,
                order_column=UserModel.created_at,
                id_column=UserModel.id,
                descending=True,
            )
            assert len(page3.items) == 1
            assert page3.has_more is False
            assert page3.next_cursor is None

            seen_ids = [u.id for u in page1.items + page2.items + page3.items]
            assert len(set(seen_ids)) == 5

        tok = encode_cursor({"id": "abc"})
        assert decode_cursor(tok) == {"id": "abc"}
        with pytest.raises(AppError) as err:
            decode_cursor("not-valid-json!!")
        assert err.value.code == ErrorCode.VALIDATION_ERROR
    finally:
        await close_engine(engine)
