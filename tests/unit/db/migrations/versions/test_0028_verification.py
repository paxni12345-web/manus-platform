"""Unit tests for Alembic migration 0028_verification.

Callers: Pytest migration test suite.
Constraints: Tests upgrade/downgrade with mocked op and SQLite in-memory DDL.
"""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import Any

import pytest
from alembic import op
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text


def test_0028_verification_upgrade_and_downgrade_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify upgrade/downgrade emit expected table, index, and PG RLS DDL."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0028_verification"
    )
    calls: list[tuple[str, Any]] = []

    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )
    monkeypatch.setattr(
        op,
        "create_table",
        lambda name, *cols, **kw: calls.append(("create_table", (name, len(cols)))),
    )
    monkeypatch.setattr(
        op,
        "create_index",
        lambda name, table, cols, **kw: calls.append(
            ("create_index", (name, table, cols))
        ),
    )
    monkeypatch.setattr(
        op,
        "drop_index",
        lambda name, table_name=None, **kw: calls.append(
            ("drop_index", (name, table_name))
        ),
    )
    monkeypatch.setattr(
        op,
        "drop_table",
        lambda name, **kw: calls.append(("drop_table", name)),
    )
    monkeypatch.setattr(op, "execute", lambda sql: calls.append(("execute", str(sql))))

    migration.upgrade()
    assert ("create_table", ("verification_runs", 7)) in calls
    assert (
        "create_index",
        (
            "ix_verification_runs_task_id_created_at",
            "verification_runs",
            ["task_id", "created_at"],
        ),
    ) in calls
    pg_sql = "\n".join(val for kind, val in calls if kind == "execute")
    assert "ALTER TABLE verification_runs ENABLE ROW LEVEL SECURITY" in pg_sql
    assert (
        "CREATE POLICY tenant_isolation_verification_runs ON verification_runs"
        in pg_sql
    )

    calls.clear()
    migration.downgrade()
    pg_down = "\n".join(val for kind, val in calls if kind == "execute")
    assert (
        "DROP POLICY IF EXISTS tenant_isolation_verification_runs ON verification_runs"
        in pg_down
    )
    assert "ALTER TABLE verification_runs DISABLE ROW LEVEL SECURITY" in pg_down
    assert (
        "drop_index",
        ("ix_verification_runs_task_id_created_at", "verification_runs"),
    ) in calls
    assert ("drop_table", "verification_runs") in calls


def test_0028_verification_sqlite_in_memory_roundtrip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Execute 0028 upgrade and downgrade against an in-memory SQLite database."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0028_verification"
    )
    engine = create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE tasks (id VARCHAR(26) PRIMARY KEY)"))
            ctx = MigrationContext.configure(conn)
            operations = Operations(ctx)

            monkeypatch.setattr(op, "get_bind", lambda: conn)
            monkeypatch.setattr(op, "create_table", operations.create_table)
            monkeypatch.setattr(op, "create_index", operations.create_index)
            monkeypatch.setattr(op, "drop_index", operations.drop_index)
            monkeypatch.setattr(op, "drop_table", operations.drop_table)
            monkeypatch.setattr(op, "execute", operations.execute)

            migration.upgrade()
            inspector = inspect(conn)
            assert "verification_runs" in inspector.get_table_names()
            col_names = {
                col["name"] for col in inspector.get_columns("verification_runs")
            }
            assert {
                "id",
                "task_id",
                "criteria",
                "verdict",
                "rounds",
                "total_cost_usd",
                "created_at",
            }.issubset(col_names)
            index_names = {
                idx["name"] for idx in inspector.get_indexes("verification_runs")
            }
            assert "ix_verification_runs_task_id_created_at" in index_names

            migration.downgrade()
            assert "verification_runs" not in inspect(conn).get_table_names()
    finally:
        engine.dispose()
