"""Tests for non-destructive time-travel restore."""

from __future__ import annotations

from packages.sandbox.ext2.snapshots.incremental import IncrementalSnapshotManager
from packages.sandbox.ext2.timetravel.restore import restore_to_step
from packages.sandbox.ext2.timetravel.timeline import TaskTimeline


def test_restore_preserves_original_history() -> None:
    snaps = IncrementalSnapshotManager()
    tl = TaskTimeline("task-res")

    s0 = snaps.create_snapshot("task-res", 0, {"main.py": b"v0"})
    tl.record_step(step_seq=0, event_id="ev-0", snapshot_id=s0.snapshot_id)

    s1 = snaps.create_snapshot("task-res", 1, {"main.py": b"v1"})
    tl.record_step(step_seq=1, event_id="ev-1", snapshot_id=s1.snapshot_id)

    s2 = snaps.create_snapshot("task-res", 2, {"main.py": b"v2"})
    tl.record_step(step_seq=2, event_id="ev-2", snapshot_id=s2.snapshot_id)

    res = restore_to_step(tl, snaps, step_seq=1)
    assert res.files == {"main.py": b"v1"}
    assert res.new_branch.snapshot_id == s1.snapshot_id
    # Original timeline and latest snapshot remain intact.
    assert len(tl.list_entries()) == 3
    latest = tl.latest()
    assert latest is not None and latest.step_seq == 2
    assert snaps.read_files(s2.snapshot_id) == {"main.py": b"v2"}
