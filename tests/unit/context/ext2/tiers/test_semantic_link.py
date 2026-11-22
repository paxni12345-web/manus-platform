"""Tests for SemanticLink tier."""

from __future__ import annotations

from packages.context.ext2.tiers.semantic_link import MemoryEntry, SemanticLink


def test_semantic_link_never_retrieves_forbidden_categories() -> None:
    """Forbidden categories are strictly excluded even when matching query."""
    link = SemanticLink(forbidden_categories={"secrets", "private_health"})
    link.add_entry(
        MemoryEntry(
            memory_id="m1",
            category="preferences",
            content="User prefers dark mode and concise Python diffs",
            tags=["ui", "python"],
        )
    )
    link.add_entry(
        MemoryEntry(
            memory_id="m2",
            category="secrets",
            content="Synthetic token placeholder for Python test",
            tags=["python"],
        )
    )
    link.add_entry(
        MemoryEntry(
            memory_id="m3",
            category="billing",
            content="Invoice cycle monthly",
            tags=["billing"],
        )
    )

    results = link.retrieve(
        "python",
        allowed_categories={"preferences", "secrets"},
    )
    assert [r.memory_id for r in results] == ["m1"]
