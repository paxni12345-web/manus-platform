"""Unit tests for Alembic migration `0008_rls_policies` and cross-tenant isolation.

Callers: Pytest B03 unit test suite.
Constraints: Verifies PG RLS DDL via mock bind, SQLite no-op, and repo tenant scope.
"""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository

EXPECTED_RLS_TABLES = (
    "users",
    "tasks",
    "usage_ledger",
    "api_keys",
    "subscriptions",
    "messages",
    "events",
    "steps",
    "files",
    "checkpoints",
    "sandboxes",
    "approvals",
)


def test_0008_rls_policies_emits_pg_ddl_and_skips_sqlite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migration = importlib.import_module(
        "packages.db.migrations.versions.0008_rls_policies"
    )
    executed: list[str] = []

    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )
    monkeypatch.setattr(op, "execute", lambda sql: executed.append(str(sql)))

    migration.upgrade()
    joined_up = "\n".join(executed)
    for table in EXPECTED_RLS_TABLES:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in joined_up
        assert f"CREATE POLICY tenant_isolation_{table} ON {table}" in joined_up

    executed.clear()
    migration.downgrade()
    joined_down = "\n".join(executed)
    for table in EXPECTED_RLS_TABLES:
        assert (
            f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}" in joined_down
        )
        assert f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY" in joined_down

    executed.clear()
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    migration.upgrade()
    migration.downgrade()
    assert executed == []


@pytest.mark.asyncio
async def test_cross_tenant_task_access_isolated_at_repository_layer() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            alice = await users.upsert_from_oauth(
                provider="google",
                subject="rls-a",
                email="rls-a@example.com",
                name="Alice",
            )
            bob = await users.upsert_from_oauth(
                provider="google",
                subject="rls-b",
                email="rls-b@example.com",
                name="Bob",
            )
            tasks = TaskRepository(session)
            alice_task = await tasks.create(
                user_id=alice.id, title="Secret", prompt="Private"
            )
            await session.commit()

            assert await tasks.get_for_user(alice_task.id, alice.id) is not None
            assert await tasks.get_for_user(alice_task.id, bob.id) is None
            assert (await tasks.list_by_user(bob.id)).items == []
    finally:
        await close_engine(engine)
