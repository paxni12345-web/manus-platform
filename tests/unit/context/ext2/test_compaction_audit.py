"""Tests for CompactionAuditor."""

from __future__ import annotations

from packages.context.ext2.compaction_audit import CompactionAuditor, ProbeQuestion
from packages.context.ext2.strategies.base import ContextItem, ContextState
from packages.context.ext2.strategies.rolling_summary import RollingSummaryStrategy


def test_failed_required_probe_rolls_back_compaction() -> None:
    """If compaction drops a required probe answer, auditor rolls back to original."""
    state = ContextState(
        items=[
            ContextItem(item_id="h", role="user", content="Start task", step=0),
            ContextItem(
                item_id="mid",
                role="assistant",
                content=("Background details " * 40)
                + "Secret project codename is ORION-99",
                step=1,
            ),
            ContextItem(item_id="t1", role="user", content="Next step", step=2),
            ContextItem(item_id="t2", role="assistant", content="Working", step=3),
            ContextItem(item_id="t3", role="user", content="Continue", step=4),
        ]
    )
    probes = [
        ProbeQuestion(
            probe_id="p1",
            question="What is the project codename?",
            expected_terms=["ORION-99"],
            required=True,
        )
    ]
    auditor = CompactionAuditor()
    _, result = auditor.compact_with_audit(
        state,
        RollingSummaryStrategy(keep_head=1, keep_tail=3, max_summary_chars=120),
        budget=60,
        probes=probes,
    )
    assert result.passed is False
    assert result.rolled_back is True
    assert result.failed_probe_ids == ["p1"]
    assert result.resulting_state == state
