"""Unit tests for Alembic migration 0030_sandbox_branches using mocked op."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0030_sandbox_branches_upgrade_and_downgrade_with_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0023 -> 0030 and PG/SQLite DDL."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0030_sandbox_branches"
    )
    assert migration.revision == "0030"
    assert migration.down_revision == "0023"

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
    assert created_tables == ["sandbox_branches", "sandbox_snapshots"]
    assert "ix_sandbox_branches_task_id" in created_indexes
    assert "ix_sandbox_branches_task_state" in created_indexes
    assert "ix_sandbox_snapshots_task_step" in created_indexes
    sql_blob = "\n".join(executed)
    assert "ALTER TABLE sandbox_branches ENABLE ROW LEVEL SECURITY" in sql_blob
    assert "ALTER TABLE sandbox_snapshots ENABLE ROW LEVEL SECURITY" in sql_blob

    executed.clear()
    migration.downgrade()
    assert dropped_tables == ["sandbox_snapshots", "sandbox_branches"]
    assert "ix_sandbox_snapshots_task_id" in dropped_indexes
    assert "ix_sandbox_branches_task_id" in dropped_indexes
    assert "DROP POLICY IF EXISTS tenant_isolation_sandbox_branches" in "\n".join(
        executed
    )

    executed.clear()
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    migration.upgrade()
    migration.downgrade()
    assert executed == []
