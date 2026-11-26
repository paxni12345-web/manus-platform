"""Unit tests for Alembic migration 0026_marketplace_partners."""

from __future__ import annotations

import importlib

import pytest
from alembic import op


def test_0026_marketplace_partners_upgrade_and_downgrade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify migration chain 0025 -> 0026 and clean upgrade/downgrade."""
    migration = importlib.import_module(
        "packages.db.migrations.versions.0026_marketplace_partners"
    )
    assert migration.revision == "0026"
    assert migration.down_revision == "0025"

    created_tables: list[str] = []
    dropped_tables: list[str] = []
    created_indexes: list[str] = []

    monkeypatch.setattr(
        op, "create_table", lambda name, *_a, **_kw: created_tables.append(name)
    )
    monkeypatch.setattr(
        op, "drop_table", lambda name, *_a, **_kw: dropped_tables.append(name)
    )
    monkeypatch.setattr(
        op, "create_index", lambda name, *_a, **_kw: created_indexes.append(name)
    )

    migration.upgrade()
    assert created_tables == [
        "listings",
        "listing_versions",
        "submissions",
        "listing_reviews",
        "creator_balances",
        "payouts",
        "partners",
        "partner_orgs",
        "white_label_themes",
        "quotes",
        "contracts",
    ]
    assert "ix_listings_owner" in created_indexes

    migration.downgrade()
    assert dropped_tables == list(reversed(created_tables))
