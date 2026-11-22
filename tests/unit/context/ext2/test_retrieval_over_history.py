"""Tests for HistoryRetriever."""

from __future__ import annotations

from packages.context.ext2.retrieval_over_history import HistoryRetriever
from packages.context.ext2.strategies.base import ContextItem, ContextState
from packages.context.ext2.tiers.episodic_log import EpisodicEvent, EpisodicLog


def test_retrieval_injects_only_relevant_old_events_within_cap() -> None:
    """Relevant compacted events are recalled into active ContextState under cap."""
    log = EpisodicLog()
    log.append(
        EpisodicEvent(
            event_id="e1",
            step=3,
            actor="executor",
            action="inspect_db",
            summary="Found index missing on invoices.tenant_id",
            tags=["postgres", "index"],
        )
    )
    log.append(
        EpisodicEvent(
            event_id="e2",
            step=4,
            actor="executor",
            action="format_css",
            summary="Adjusted button padding to 8px",
            tags=["ui"],
        )
    )

    retriever = HistoryRetriever(log)
    state = ContextState(
        items=[ContextItem(item_id="cur", role="user", content="Why is query slow?")]
    )
    updated = retriever.inject_into_state(
        state, "invoices tenant_id index", max_tokens=200
    )
    joined = "\n".join(i.content for i in updated.items)
    assert "invoices.tenant_id" in joined
    assert "button padding" not in joined
