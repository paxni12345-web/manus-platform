"""Unit tests for Alembic migration 0033_costplan using mocked op."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import Any

import pytest
from alembic import op


def test_0033_costplan_upgrade_and_downgrade_with_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify upgrade/downgrade DDL for PostgreSQL (with RLS) and SQLite."""
    migration = importlib.import_module("packages.db.migrations.versions.0033_costplan")
    assert migration.revision == "0033"
    assert migration.down_revision == "0032"

    created_tables: list[str] = []
    dropped_tables: list[str] = []
    created_indexes: list[str] = []
    dropped_indexes: list[str] = []
    executed: list[str] = []

    def _create_table(name: str, *_args: Any, **_kwargs: Any) -> None:
        created_tables.append(name)

    def _drop_table(name: str, *_args: Any, **_kwargs: Any) -> None:
        dropped_tables.append(name)

    def _create_index(name: str, *_args: Any, **_kwargs: Any) -> None:
        created_indexes.append(name)

    def _drop_index(name: str, *_args: Any, **_kwargs: Any) -> None:
        dropped_indexes.append(name)

    monkeypatch.setattr(op, "create_table", _create_table)
    monkeypatch.setattr(op, "drop_table", _drop_table)
    monkeypatch.setattr(op, "create_index", _create_index)
    monkeypatch.setattr(op, "drop_index", _drop_index)
    monkeypatch.setattr(op, "execute", lambda sql: executed.append(str(sql)))
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )

    migration.upgrade()
    assert created_tables == ["cost_estimates"]
    assert "ix_cost_estimates_task_id" in created_indexes
    assert "ix_cost_estimates_user_created" in created_indexes
    joined_up = "\n".join(executed)
    assert "ALTER TABLE cost_estimates ENABLE ROW LEVEL SECURITY" in joined_up
    assert (
        "CREATE POLICY tenant_isolation_cost_estimates ON cost_estimates" in joined_up
    )

    executed.clear()
    migration.downgrade()
    assert dropped_tables == ["cost_estimates"]
    assert "ix_cost_estimates_task_id" in dropped_indexes
    joined_down = "\n".join(executed)
    assert (
        "DROP POLICY IF EXISTS tenant_isolation_cost_estimates ON cost_estimates"
        in joined_down
    )
    assert "ALTER TABLE cost_estimates DISABLE ROW LEVEL SECURITY" in joined_down

    executed.clear()
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    migration.upgrade()
    migration.downgrade()
    assert executed == []
