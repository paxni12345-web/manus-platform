"""Unit tests for Alembic migration `0032_security_ext2`.

Callers: Pytest B624 migration test suite.
Constraints: Tests upgrade/downgrade via mocked `op`, isolated from 0028 file presence.
"""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0032_security_ext2_upgrade_and_downgrade_postgresql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify table creation, PG RLS DDL, and clean downgrade via mocked `op`."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0032_security_ext2"
    )
    assert migration.revision == "0032"
    assert migration.down_revision == "0028"

    created_tables: list[str] = []
    dropped_tables: list[str] = []
    executed_sql: list[str] = []

    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )
    monkeypatch.setattr(
        op,
        "create_table",
        lambda name, *args, **kwargs: created_tables.append(str(name)),
    )
    monkeypatch.setattr(op, "create_index", lambda *args, **kwargs: None)
    monkeypatch.setattr(op, "drop_index", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        op,
        "drop_table",
        lambda name, *args, **kwargs: dropped_tables.append(str(name)),
    )
    monkeypatch.setattr(op, "execute", lambda sql: executed_sql.append(str(sql)))

    migration.upgrade()
    assert created_tables == ["org_policy_docs", "canary_events"]
    joined_up = "\n".join(executed_sql)
    for table in ("org_policy_docs", "canary_events"):
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in joined_up
        assert f"CREATE POLICY tenant_isolation_{table} ON {table}" in joined_up

    executed_sql.clear()
    migration.downgrade()
    assert dropped_tables == ["canary_events", "org_policy_docs"]
    joined_down = "\n".join(executed_sql)
    for table in ("org_policy_docs", "canary_events"):
        assert (
            f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}" in joined_down
        )
        assert f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY" in joined_down


def test_0032_security_ext2_skips_rls_on_sqlite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify SQLite upgrade/downgrade creates/drops tables without PG RLS SQL."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0032_security_ext2"
    )
    created_tables: list[str] = []
    dropped_tables: list[str] = []
    executed_sql: list[str] = []

    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    monkeypatch.setattr(
        op,
        "create_table",
        lambda name, *args, **kwargs: created_tables.append(str(name)),
    )
    monkeypatch.setattr(op, "create_index", lambda *args, **kwargs: None)
    monkeypatch.setattr(op, "drop_index", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        op,
        "drop_table",
        lambda name, *args, **kwargs: dropped_tables.append(str(name)),
    )
    monkeypatch.setattr(op, "execute", lambda sql: executed_sql.append(str(sql)))

    migration.upgrade()
    migration.downgrade()
    assert created_tables == ["org_policy_docs", "canary_events"]
    assert dropped_tables == ["canary_events", "org_policy_docs"]
    assert executed_sql == []
