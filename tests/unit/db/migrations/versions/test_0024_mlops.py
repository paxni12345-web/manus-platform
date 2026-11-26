"""Unit tests for Alembic migration 0024_mlops upgrade and downgrade."""

from __future__ import annotations

import importlib

import pytest
from alembic import op

EXPECTED_TABLES = [
    "trajectory_index",
    "datasets",
    "dataset_members",
    "training_runs",
    "experiment_runs",
    "rollouts",
    "prompt_versions",
]


def test_0024_mlops_upgrade_and_downgrade(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify revision 0021 -> 0024, table creation, and reverse downgrade."""
    migration = importlib.import_module("packages.db.migrations.versions.0024_mlops")
    assert migration.revision == "0024"
    assert migration.down_revision == "0021"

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

    migration.upgrade()
    assert created_tables == EXPECTED_TABLES
    assert len(created_indexes) == 10

    migration.downgrade()
    assert dropped_tables == list(reversed(EXPECTED_TABLES))
    assert len(dropped_indexes) == 10
