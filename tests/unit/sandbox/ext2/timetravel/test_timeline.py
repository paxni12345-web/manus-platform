"""Tests for time-travel timeline."""

from __future__ import annotations

from packages.sandbox.ext2.timetravel.timeline import TaskTimeline


def test_jump_to_any_step_with_snapshot() -> None:
    tl = TaskTimeline("task-tl")
    for seq in range(5):
        tl.record_step(
            step_seq=seq,
            event_id=f"evt-{seq}",
            snapshot_id=f"snap-{seq}",
            tool_name="shell",
        )

    entry = tl.get_step(2)
    assert entry is not None
    assert entry.snapshot_id == "snap-2"
    assert entry.event_id == "evt-2"
    assert tl.get_step(99) is None
    latest = tl.latest()
    assert latest is not None and latest.step_seq == 4
