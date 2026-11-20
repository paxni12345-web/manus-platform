"""Unit tests for packages/context/relevance.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.context.relevance import MemoryItem, rank_relevant, score_relevance


def test_rank_relevant_selects_on_topic_items_over_newer_noise() -> None:
    """Relevant older notes rank strictly above irrelevant brand-new notes."""
    now = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)
    items = [
        MemoryItem(
            item_id="db-rls",
            title="PostgreSQL RLS Policies",
            content="Tenant isolation relies on app.current_tenant_id in Postgres.",
            path="findings/db-rls.md",
            updated_at=now - timedelta(hours=24),
        ),
        MemoryItem(
            item_id="db-migration",
            title="Alembic Schema Notes",
            content="Migration 0008 configures PostgreSQL RLS.",
            path="notes.md",
            updated_at=now - timedelta(hours=2),
        ),
        MemoryItem(
            item_id="css-noise",
            title="Sidebar Styling",
            content="Tailwind flex layout spacing and button hover colors.",
            path="findings/ui.md",
            updated_at=now,
        ),
    ]

    ranked = rank_relevant("postgresql rls migration", items, now=now)
    ids = [entry.item.item_id for entry in ranked]
    assert "css-noise" not in ids
    assert set(ids) == {"db-rls", "db-migration"}
    assert ranked[0].score > 0.0


def test_relevance_supports_thai_unicode_and_recency_tie_break() -> None:
    """Thai/Unicode phrases match accurately and newer matches win ties."""
    now = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)
    older = MemoryItem(
        item_id="old-th",
        title="รายงานฐานข้อมูล",
        content="การเชื่อมต่อฐานข้อมูล PostgreSQL ล้มเหลวเพราะหมดเวลา",
        updated_at=now - timedelta(days=5),
    )
    newer = MemoryItem(
        item_id="new-th",
        title="รายงานฐานข้อมูล",
        content="การเชื่อมต่อฐานข้อมูล PostgreSQL ล้มเหลวเพราะหมดเวลา",
        updated_at=now - timedelta(minutes=10),
    )
    unrelated = MemoryItem(
        item_id="other-th",
        title="สีปุ่มหน้าเว็บ",
        content="การตั้งค่าธีมสีสว่างและสีมืดในเบราว์เซอร์",
        updated_at=now,
    )

    ranked = rank_relevant("เชื่อมต่อฐานข้อมูล", [older, newer, unrelated], now=now)
    assert [r.item.item_id for r in ranked] == ["new-th", "old-th"]
    assert score_relevance("เชื่อมต่อฐานข้อมูล", unrelated, now=now).score == 0.0
