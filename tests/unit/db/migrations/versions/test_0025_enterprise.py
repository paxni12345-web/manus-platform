"""Unit tests for Alembic migration 0025_enterprise using mocked op."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0025_enterprise_upgrade_and_downgrade_with_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0014 -> 0025, tables, PG RLS, and downgrade."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0025_enterprise"
    )
    assert migration.revision == "0025"
    assert migration.down_revision == "0014"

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
    assert created_tables == [
        "dlp_policies",
        "dlp_findings",
        "legal_holds",
        "hold_custodians",
        "compliance_evidence",
        "org_key_configs",
        "siem_configs",
        "org_session_policies",
        "org_ip_allowlists",
        "approval_requests_multi",
    ]
    sql_blob = "\n".join(executed)
    for tbl in created_tables:
        assert f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY" in sql_blob
        assert f"CREATE POLICY tenant_isolation_{tbl} ON {tbl}" in sql_blob

    executed.clear()
    migration.downgrade()
    assert dropped_tables == list(reversed(created_tables))
    assert "DROP POLICY IF EXISTS tenant_isolation_dlp_policies" in "\n".join(executed)

    executed.clear()
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    migration.upgrade()
    migration.downgrade()
    assert executed == []
