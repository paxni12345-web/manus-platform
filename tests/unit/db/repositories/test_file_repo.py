"""Unit tests for `packages.db.repositories.file_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Tests version increments on overwrite, deliverables, traversal rejection.
"""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.file_repo import FileRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_file_repo_increments_version_and_blocks_traversal() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            u = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="sub-file",
                email="file@example.com",
                name="File",
            )
            task = await TaskRepository(session).create(
                user_id=u.id, title="Files", prompt="Write"
            )
            repo = FileRepository(session)

            v1 = await repo.upsert_by_path(
                task_id=task.id,
                path="reports/summary.md",
                mime="text/markdown",
                size=100,
                storage_key="k/v1",
            )
            v2 = await repo.upsert_by_path(
                task_id=task.id,
                path="reports/summary.md",
                mime="text/markdown",
                size=220,
                storage_key="k/v2",
                is_deliverable=True,
            )
            assert v1.version == 1
            assert v2.version == 2

            latest = await repo.get_latest_by_path(task.id, "reports/summary.md")
            assert latest is not None and latest.version == 2
            assert len(await repo.list_by_task(task.id, latest_only=True)) == 1
            assert len(await repo.list_by_task(task.id, latest_only=False)) == 2
            assert [f.version for f in await repo.list_deliverables(task.id)] == [2]

            with pytest.raises(AppError) as err:
                await repo.upsert_by_path(
                    task_id=task.id,
                    path="../../etc/passwd",
                    mime="text/plain",
                    size=1,
                    storage_key="k/bad",
                )
            assert err.value.code == ErrorCode.PATH_TRAVERSAL
            await session.commit()
    finally:
        await close_engine(engine)
