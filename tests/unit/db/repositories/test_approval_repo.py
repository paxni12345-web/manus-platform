"""Unit tests for `packages.db.repositories.approval_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Tests idempotent CAS resolve, expiry on resolve, and batch reaping.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.tool import RiskLevel
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.approval_repo import ApprovalRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_approval_repo_idempotent_resolve_and_expiry() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            user = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="ap-sub",
                email="approval@example.com",
                name="Approver",
            )
            task = await TaskRepository(session).create(
                user_id=user.id,
                title="Deploy",
                prompt="Deploy app",
            )
            repo = ApprovalRepository(session)
            now = utc_now()

            active = await repo.create(
                task_id=task.id,
                action="shell:rm -rf /workspace/tmp",
                expires_at=now + timedelta(minutes=10),
                risk=RiskLevel.high,
            )
            stale = await repo.create(
                task_id=task.id,
                action="browser:submit_form",
                expires_at=now - timedelta(minutes=1),
                risk=RiskLevel.high,
            )
            reapable = await repo.create(
                task_id=task.id,
                action="shell:curl",
                expires_at=now - timedelta(seconds=5),
            )
            await session.commit()

            assert len(await repo.list_pending_for_task(task.id)) == 3
            assert await repo.get_pending_for_task(task.id) is not None

            first = await repo.resolve(
                active.id, approved=True, resolved_by=user.id, now=now
            )
            second = await repo.resolve(
                active.id, approved=False, resolved_by="other", now=now
            )
            assert first.status == "approved"
            assert second.status == "approved"
            assert second.resolved_by == user.id

            expired_on_resolve = await repo.resolve(
                stale.id,
                approved=True,
                resolved_by=user.id,
                now=now,
            )
            assert expired_on_resolve.status == "expired"

            expired_count = await repo.expire_due(now=now)
            assert expired_count == 1
            await session.refresh(reapable)
            reaped = await repo.get(reapable.id)
            assert reaped is not None and reaped.status == "expired"
            assert await repo.list_pending_for_task(task.id) == []
            await session.commit()
    finally:
        await close_engine(engine)
