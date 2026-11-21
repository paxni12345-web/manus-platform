"""Unit tests for Alembic migration `0020_rls_ext` and full head roundtrip.

Callers: Pytest E0 migration test suite.
Constraints: Verifies PG RLS DDL via mock bind, SQLite no-op, and 0001->0020->base.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command, op
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import Connection

from packages.db.engine import close_engine, create_db_engine


def _alembic_config(url: str) -> Config:
    repo_root = Path(__file__).resolve().parents[5]
    cfg = Config(str(repo_root / "packages" / "db" / "migrations" / "alembic.ini"))
    cfg.set_main_option(
        "script_location",
        str(repo_root / "packages" / "db" / "migrations"),
    )
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_0020_rls_ext_emits_pg_ddl_and_skips_sqlite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migration = importlib.import_module("packages.db.migrations.versions.0020_rls_ext")
    executed: list[str] = []

    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )
    monkeypatch.setattr(op, "execute", lambda sql: executed.append(str(sql)))

    migration.upgrade()
    joined_up = "\n".join(executed)
    for table, _ in migration._TABLE_POLICIES:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in joined_up
        assert f"CREATE POLICY tenant_isolation_{table} ON {table}" in joined_up

    executed.clear()
    migration.downgrade()
    joined_down = "\n".join(executed)
    for table, _ in migration._TABLE_POLICIES:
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
async def test_full_head_0020_roundtrip(tmp_path: Path) -> None:
    url = f"sqlite+aiosqlite:///{tmp_path / 'm0020_full.db'}"
    engine = create_db_engine(url)
    cfg = _alembic_config(url)

    def _up(sync_conn: Connection) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.upgrade(cfg, "head")
        return set(inspect(sync_conn).get_table_names())

    def _down(sync_conn: Connection) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.downgrade(cfg, "base")
        return set(inspect(sync_conn).get_table_names())

    try:
        async with engine.begin() as conn:
            tables = await conn.run_sync(_up)
            assert {
                "connector_accounts",
                "skills",
                "memory_chunks",
                "schedules",
                "organizations",
                "notifications",
                "task_templates",
                "takeover_sessions",
                "feature_flags",
                "retention_jobs",
            }.issubset(tables)
            tables_base = await conn.run_sync(_down)
            assert "connector_accounts" not in tables_base
            assert "tasks" not in tables_base
    finally:
        await close_engine(engine)
