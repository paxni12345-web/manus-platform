"""Tests for AttentionBudget."""

from __future__ import annotations

from packages.context.ext2.attention_budget import AttentionBudget, AttentionItem


def test_attention_budget_ranks_by_relevance_when_over_cap() -> None:
    """When candidates exceed caps, highest-relevance and pinned items win."""
    budget = AttentionBudget(max_tools=2, max_files=2, max_items=4)
    candidates = [
        AttentionItem(item_id="t-low", kind="tool", relevance=0.2),
        AttentionItem(item_id="t-high", kind="tool", relevance=0.95),
        AttentionItem(item_id="t-mid", kind="tool", relevance=0.7),
        AttentionItem(item_id="f-1", kind="file", relevance=0.9),
        AttentionItem(item_id="f-2", kind="file", relevance=0.8),
        AttentionItem(item_id="f-3", kind="file", relevance=0.1),
    ]
    selected = budget.select(candidates)
    ids = {i.item_id for i in selected}
    assert len(selected) == 4
    assert "t-high" in ids
    assert "t-mid" in ids
    assert "t-low" not in ids
    assert "f-3" not in ids
