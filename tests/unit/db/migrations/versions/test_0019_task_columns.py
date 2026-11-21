"""Unit tests for Alembic migration `0019_task_columns` zero-downtime safety.

Callers: Pytest E0 migration test suite.
Constraints: Inserts Phase 1 rows before 0019, verifies intact after upgrade/downgrade.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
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
async def test_0019_preserves_existing_tasks_and_users_across_upgrade_downgrade(
    tmp_path: Path,
) -> None:
    url = f"sqlite+aiosqlite:///{tmp_path / 'm0019.db'}"
    engine = create_db_engine(url)
    cfg = _alembic_config(url)

    def _run_upgrade(sync_conn: Connection, target: str) -> None:
        cfg.attributes["connection"] = sync_conn
        command.upgrade(cfg, target)

    def _run_downgrade(sync_conn: Connection, target: str) -> None:
        cfg.attributes["connection"] = sync_conn
        command.downgrade(cfg, target)

    def _columns(sync_conn: Connection, table: str) -> set[str]:
        return {col["name"] for col in inspect(sync_conn).get_columns(table)}

    try:
        async with engine.begin() as conn:
            await conn.run_sync(_run_upgrade, "0018")
            await conn.execute(
                text(
                    "INSERT INTO users (id, email, name) VALUES "
                    "('01JUSR00000000000000000001', 'u1@example.com', 'User One')"
                )
            )
            await conn.execute(
                text(
                    "INSERT INTO tasks (id, user_id, title, prompt, budget_usd, "
                    "budget_max_steps, budget_max_seconds, spent_usd) VALUES "
                    "('01JTSK00000000000000000001', "
                    "'01JUSR00000000000000000001', "
                    "'Legacy Task', 'Do work', 1.0, 80, 1800, 0.0)"
                )
            )

            await conn.run_sync(_run_upgrade, "0019")
            task_cols = await conn.run_sync(_columns, "tasks")
            user_cols = await conn.run_sync(_columns, "users")
            assert {
                "org_id",
                "template_id",
                "schedule_id",
                "trigger_id",
                "parent_task_id",
            }.issubset(task_cols)
            assert {
                "default_org_id",
                "consent_analytics",
                "consent_trajectory",
            }.issubset(user_cols)

            row = (
                await conn.execute(
                    text(
                        "SELECT title, org_id FROM tasks "
                        "WHERE id = '01JTSK00000000000000000001'"
                    )
                )
            ).fetchone()
            assert row is not None and row[0] == "Legacy Task" and row[1] is None

            await conn.run_sync(_run_downgrade, "0018")
            task_cols_after = await conn.run_sync(_columns, "tasks")
            assert "org_id" not in task_cols_after
            row_after = (
                await conn.execute(
                    text(
                        "SELECT title FROM tasks "
                        "WHERE id = '01JTSK00000000000000000001'"
                    )
                )
            ).fetchone()
            assert row_after is not None and row_after[0] == "Legacy Task"
    finally:
        await close_engine(engine)
