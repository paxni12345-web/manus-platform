"""Unit tests for packages/agent_core/long_horizon/checkpoint_compaction.py."""

from __future__ import annotations

from packages.agent_core.long_horizon.checkpoint_compaction import compact_checkpoints


def test_checkpoint_compaction_preserves_artifacts_and_recent_events() -> None:
    events = [
        {
            "step": i,
            "type": "tool_result",
            "summary": f"step {i}",
            "artifact": f"f{i}.md",
        }
        for i in range(1, 11)
    ]
    compacted = compact_checkpoints(
        "task-9", goal="Research AI", events=events, keep_recent=3
    )
    assert compacted.compacted_event_count == 7
    assert len(compacted.recent_events) == 3
    assert compacted.current_step == 10
    assert "f1.md" in compacted.artifacts
    assert "f10.md" in compacted.artifacts
