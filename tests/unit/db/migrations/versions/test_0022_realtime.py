"""Unit tests for Alembic migration 0022_realtime using mocked op."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0022_realtime_upgrade_and_downgrade_with_mocked_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0029 -> 0022 and PG/SQLite DDL."""
    migration = importlib.import_module("packages.db.migrations.versions.0022_realtime")
    assert migration.revision == "0022"
    assert migration.down_revision == "0029"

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
        "voice_sessions",
        "transcripts",
        "call_records",
        "render_jobs",
    ]
    assert "ix_voice_sessions_user_id" in created_indexes
    assert "ix_transcripts_retention_until" in created_indexes
    assert "ix_call_records_user_id" in created_indexes
    assert "ix_render_jobs_task_id" in created_indexes
    assert "ALTER TABLE voice_sessions ENABLE ROW LEVEL SECURITY" in "\n".join(executed)

    executed.clear()
    migration.downgrade()
    assert dropped_tables == [
        "render_jobs",
        "call_records",
        "transcripts",
        "voice_sessions",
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
