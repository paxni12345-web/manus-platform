"""Tests for EpisodicLog tier."""

from __future__ import annotations

from packages.context.ext2.tiers.episodic_log import EpisodicEvent, EpisodicLog


def test_session_search_finds_compacted_events() -> None:
    """Events archived in EpisodicLog remain searchable by keyword and actor."""
    log = EpisodicLog()
    log.append(
        EpisodicEvent(
            event_id="e1",
            step=1,
            actor="planner",
            action="create_schema",
            summary="Defined PostgreSQL orders table with partition key",
            tags=["postgres", "schema"],
        )
    )
    log.append(
        EpisodicEvent(
            event_id="e2",
            step=2,
            actor="executor",
            action="run_tests",
            summary="Executed unit suite with 14 passing tests",
            tags=["pytest"],
        )
    )

    hits = log.session_search("partition orders", actor="planner")
    assert len(hits) == 1
    assert hits[0].event_id == "e1"
