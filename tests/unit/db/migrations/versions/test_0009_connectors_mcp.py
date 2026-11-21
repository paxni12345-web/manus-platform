"""Unit tests for Alembic migration `0009_connectors_mcp` upgrade/downgrade.

Callers: Pytest E0 migration test suite.
Constraints: Runs Alembic SQLite upgrade -> downgrade -> re-upgrade roundtrip.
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
async def test_0009_connectors_mcp_upgrade_downgrade_reupgrade(tmp_path: Path) -> None:
    url = f"sqlite+aiosqlite:///{tmp_path / 'm0009.db'}"
    engine = create_db_engine(url)
    cfg = _alembic_config(url)
    expected = {"connector_accounts", "connector_tokens", "mcp_servers"}

    def _upgrade(sync_conn: Connection, target: str) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.upgrade(cfg, target)
        return set(inspect(sync_conn).get_table_names())

    def _downgrade(sync_conn: Connection, target: str) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.downgrade(cfg, target)
        return set(inspect(sync_conn).get_table_names())

    try:
        async with engine.begin() as conn:
            tables_up = await conn.run_sync(_upgrade, "0009")
            assert expected.issubset(tables_up)

            tables_down = await conn.run_sync(_downgrade, "0008_rls_policies")
            assert not (expected & tables_down)

            tables_reup = await conn.run_sync(_upgrade, "0009")
            assert expected.issubset(tables_reup)
    finally:
        await close_engine(engine)
