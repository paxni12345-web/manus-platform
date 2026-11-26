"""Unit tests for Alembic migration 0027_support_tools with PG RLS."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0027_support_tools_upgrade_and_downgrade_with_rls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0026 -> 0027, PG RLS policies, and downgrade."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0027_support_tools"
    )
    assert migration.revision == "0027"
    assert migration.down_revision == "0026"

    created_tables: list[str] = []
    dropped_tables: list[str] = []
    created_indexes: list[str] = []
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
    monkeypatch.setattr(op, "execute", lambda sql: executed.append(str(sql)))
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )

    migration.upgrade()
    assert created_tables == ["support_cases", "impersonation_sessions"]
    sql_blob = "\n".join(executed)
    for tbl in created_tables:
        assert f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY" in sql_blob
        assert f"CREATE POLICY tenant_isolation_{tbl} ON {tbl}" in sql_blob

    executed.clear()
    migration.downgrade()
    assert dropped_tables == ["impersonation_sessions", "support_cases"]
    assert "DROP POLICY IF EXISTS tenant_isolation_impersonation_sessions" in "\n".join(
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
