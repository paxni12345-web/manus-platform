"""Unit tests for Alembic migration 0029_learning using mocked op."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0029_learning_upgrade_and_downgrade_with_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0031 -> 0029 and PG/SQLite DDL."""
    migration = importlib.import_module("packages.db.migrations.versions.0029_learning")
    assert migration.revision == "0029"
    assert migration.down_revision == "0031"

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
    assert created_tables == [
        "learning_proposals",
        "learning_lineage",
        "learning_consents",
    ]
    assert "ix_learning_proposals_owner" in created_indexes
    assert "ix_learning_lineage_task_id" in created_indexes
    assert "ix_learning_consents_owner" in created_indexes
    assert "ALTER TABLE learning_proposals ENABLE ROW LEVEL SECURITY" in "\n".join(
        executed
    )

    executed.clear()
    migration.downgrade()
    assert dropped_tables == [
        "learning_consents",
        "learning_lineage",
        "learning_proposals",
    ]

    executed.clear()
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    migration.upgrade()
    migration.downgrade()
    assert executed == []
