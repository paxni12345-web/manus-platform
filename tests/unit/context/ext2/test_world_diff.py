"""Tests for diff_world_states."""

from __future__ import annotations

from pathlib import Path

from packages.context.ext2.world_diff import diff_world_states
from packages.context.ext2.world_state import WorldStateSnapshot


def test_file_modified_during_sleep_is_detected_before_resume(tmp_path: Path) -> None:
    """Agent detects external file modification between checkpoint and resume."""
    target = tmp_path / "config.yaml"
    target.write_text("timeout: 10\n", encoding="utf-8")
    ckpt = WorldStateSnapshot.from_paths("ckpt-sleep", [target])

    # External modification while agent slept
    target.write_text("timeout: 30\n", encoding="utf-8")
    resumed = WorldStateSnapshot.from_paths("resume-wake", [target])

    report = diff_world_states(ckpt, resumed)
    assert report.has_changes is True
    assert len(report.changes) == 1
    assert report.changes[0].kind == "file"
    assert report.changes[0].change_type == "modified"
    assert "config.yaml" in report.summarize()
