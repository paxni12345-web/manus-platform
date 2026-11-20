"""Unit tests for Alembic migration `0001_core_tables` and full head/base roundtrip.

Callers: Pytest B03 unit test suite.
Constraints: Runs Alembic SQLite upgrade/downgrade without a live Postgres server.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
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


@pytest.mark.asyncio
async def test_0001_core_tables_and_full_head_upgrade_downgrade(tmp_path: Path) -> None:
    url = f"sqlite+aiosqlite:///{tmp_path / 'alembic_roundtrip.db'}"
    engine = create_db_engine(url)
    cfg = _alembic_config(url)

    def _run_upgrade_0001(sync_conn: Connection) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.upgrade(cfg, "0001_core_tables")
        return set(inspect(sync_conn).get_table_names())

    def _run_downgrade_base(sync_conn: Connection) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.downgrade(cfg, "base")
        return set(inspect(sync_conn).get_table_names())

    def _run_upgrade_head(sync_conn: Connection) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.upgrade(cfg, "head")
        return set(inspect(sync_conn).get_table_names())

    try:
        async with engine.begin() as conn:
            tables_0001 = await conn.run_sync(_run_upgrade_0001)
            assert {"users", "tasks", "messages", "steps"}.issubset(tables_0001)

            tables_after_down1 = await conn.run_sync(_run_downgrade_base)
            assert not ({"users", "tasks", "messages", "steps"} & tables_after_down1)

            tables_head = await conn.run_sync(_run_upgrade_head)
            assert {
                "users",
                "tasks",
                "messages",
                "steps",
                "events",
                "files",
                "checkpoints",
                "sandboxes",
                "usage_ledger",
                "plans",
                "subscriptions",
                "api_keys",
                "audit_log",
                "approvals",
            }.issubset(tables_head)

            tables_after_down_all = await conn.run_sync(_run_downgrade_base)
            assert "tasks" not in tables_after_down_all
            assert "approvals" not in tables_after_down_all
    finally:
        await close_engine(engine)
