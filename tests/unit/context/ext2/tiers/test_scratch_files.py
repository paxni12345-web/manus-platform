"""Tests for ScratchFiles tier."""

from __future__ import annotations

from pathlib import Path

from packages.context.ext2.tiers.scratch_files import ScratchFiles


def test_scratch_files_restored_on_resume(tmp_path: Path) -> None:
    """Scratch files written before pause are read back cleanly on resume."""
    scratch = ScratchFiles(tmp_path)
    scratch.write("notes.md", "# Notes\n- Keep API v2")
    scratch.append("todo.md", "- [ ] Verify webhook signature")
    scratch.write("findings.md", "Latency p99 is 45ms")

    new_session = ScratchFiles(tmp_path)
    restored = new_session.restore_on_resume()
    assert set(restored.keys()) == {"findings.md", "notes.md", "todo.md"}
    assert "Keep API v2" in restored["notes.md"]
    assert "Verify webhook signature" in restored["todo.md"]
