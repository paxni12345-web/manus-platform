"""Unit tests for `packages.db.repositories.audit_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Tests append-only inserts, keyset queries, and forbidden mutations.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.audit_repo import AuditRepository


@pytest.mark.asyncio
async def test_audit_repo_append_only_queries_and_immutability() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = AuditRepository(session)
            t0 = utc_now()
            await repo.append(
                actor="user:1",
                action="task.create",
                target="task:100",
                meta={"mode": "deep"},
                ip="203.0.113.10",
                created_at=t0,
            )
            await repo.append(
                actor="user:1",
                action="task.cancel",
                target="task:100",
                created_at=t0 + timedelta(seconds=1),
            )
            await repo.record(
                actor="user:2",
                action="api_key.revoke",
                target="key:9",
                meta={"reason": "rotation"},
            )
            await session.commit()

            by_actor = await repo.list_by_actor("user:1", limit=1)
            assert len(by_actor.items) == 1
            assert by_actor.next_cursor is not None
            page2 = await repo.list_by_actor(
                "user:1", cursor=by_actor.next_cursor, limit=5
            )
            assert len(page2.items) == 1
            assert {by_actor.items[0].action, page2.items[0].action} == {
                "task.create",
                "task.cancel",
            }

            by_target = await repo.list_by_target("task:100")
            assert len(by_target.items) == 2

            filtered = await repo.query(actor="user:2", action="api_key.revoke")
            assert len(filtered.items) == 1 and filtered.items[0].target == "key:9"

            with pytest.raises(AppError) as update_err:
                await repo.update("any-id", action="tamper")
            assert update_err.value.code == ErrorCode.AUTH_FORBIDDEN

            with pytest.raises(AppError) as delete_err:
                await repo.delete("any-id")
            assert delete_err.value.code == ErrorCode.AUTH_FORBIDDEN
    finally:
        await close_engine(engine)
