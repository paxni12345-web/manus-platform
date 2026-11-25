"""Tests for file provenance tracking."""

from __future__ import annotations

from packages.sandbox.ext2.snapshots.provenance import (
    ProvenanceAction,
    ProvenanceTracker,
)


def test_can_query_file_origin_and_modifiers() -> None:
    tracker = ProvenanceTracker()
    tracker.record(
        "src/app.py",
        action=ProvenanceAction.created,
        step_seq=1,
        tool_name="file_write",
        snapshot_id="snap-1",
    )
    tracker.record(
        "src/app.py",
        action=ProvenanceAction.modified,
        step_seq=3,
        tool_name="file_edit",
        snapshot_id="snap-3",
    )

    prov = tracker.get_file_provenance("src/app.py")
    assert prov.creator is not None
    assert prov.creator.step_seq == 1
    assert prov.creator.tool_name == "file_write"
    assert prov.last_modifier is not None
    assert prov.last_modifier.step_seq == 3
    assert prov.last_modifier.tool_name == "file_edit"
    assert len(prov.history) == 2
    assert tracker.files_by_tool("file_edit") == ["src/app.py"]
    assert tracker.files_at_step(1) == ["src/app.py"]
