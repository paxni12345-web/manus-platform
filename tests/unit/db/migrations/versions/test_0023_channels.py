"""Unit tests for Alembic migration 0023_channels using mocked op."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0023_channels_upgrade_and_downgrade_with_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0033 -> 0023 and PG/SQLite DDL."""
    migration = importlib.import_module("packages.db.migrations.versions.0023_channels")
    assert migration.revision == "0023"
    assert migration.down_revision == "0033"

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
        "channel_configs",
        "external_identities",
        "channel_message_log",
    ]
    assert "ix_channel_configs_owner" in created_indexes
    assert "ix_external_identities_user_id" in created_indexes
    assert "ix_channel_message_log_event_id" in created_indexes
    assert "ALTER TABLE channel_configs ENABLE ROW LEVEL SECURITY" in "\n".join(
        executed
    )

    executed.clear()
    migration.downgrade()
    assert dropped_tables == [
        "channel_message_log",
        "external_identities",
        "channel_configs",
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
