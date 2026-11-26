"""Unit tests for Alembic migration 0021_gui_sessions."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from alembic import op


def test_0021_gui_sessions_upgrade_and_downgrade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0027 -> 0021, tables, task index, and downgrade."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0021_gui_sessions"
    )
    assert migration.revision == "0021"
    assert migration.down_revision == "0027"

    created_tables: list[str] = []
    dropped_tables: list[str] = []
    created_indexes: list[str] = []
    dropped_indexes: list[str] = []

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
    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )

    migration.upgrade()
    assert created_tables == ["gui_sessions", "gui_steps"]
    assert "ix_gui_sessions_task_id" in created_indexes
    assert "ix_gui_steps_session_step" in created_indexes

    migration.downgrade()
    assert dropped_tables == ["gui_steps", "gui_sessions"]
    assert "ix_gui_steps_session_step" in dropped_indexes
    assert "ix_gui_sessions_task_id" in dropped_indexes
