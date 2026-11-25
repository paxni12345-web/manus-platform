"""Unit tests for Alembic migration 0031_multi_agent using mocked op."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0031_multi_agent_upgrade_and_downgrade_with_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0030 -> 0031 and PG/SQLite DDL."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0031_multi_agent"
    )
    assert migration.revision == "0031"
    assert migration.down_revision == "0030"

    created_tables: list[str] = []
    dropped_tables: list[str] = []
    created_indexes: list[str] = []
    dropped_indexes: list[str] = []
    executed: list[str] = []

    monkeypatch.setattr(
        op, "create_table", lambda name, *_a, **_kw: created_tables.append(name)
    )
    monkeypatch.setattr(
        op, "drop_table", lambda name, *_a, **_kw: dropped_tables.append(name)
    )
    monkeypatch.setattr(
        op, "create_index", lambda name, *_a, **_kw: created_indexes.append(name)
    )
    monkeypatch.setattr(
        op, "drop_index", lambda name, *_a, **_kw: dropped_indexes.append(name)
    )
    monkeypatch.setattr(op, "execute", lambda sql: executed.append(str(sql)))
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )

    migration.upgrade()
    assert created_tables == ["agent_runs", "blackboard_entries"]
    assert "ix_agent_runs_task_id" in created_indexes
    assert "ix_blackboard_entries_task_id" in created_indexes
    assert "ALTER TABLE agent_runs ENABLE ROW LEVEL SECURITY" in "\n".join(executed)

    executed.clear()
    migration.downgrade()
    assert dropped_tables == ["blackboard_entries", "agent_runs"]

    executed.clear()
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    migration.upgrade()
    migration.downgrade()
    assert executed == []
