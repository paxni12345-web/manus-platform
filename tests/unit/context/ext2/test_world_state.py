"""Tests for WorldStateSnapshot."""

from __future__ import annotations

from pathlib import Path

from packages.context.ext2.world_state import UrlEntry, WorldStateSnapshot


def test_world_state_snapshot_captures_and_compares_state(tmp_path: Path) -> None:
    """WorldStateSnapshot hashes files and stores URLs and variables."""
    f1 = tmp_path / "app.py"
    f1.write_text("print('v1')", encoding="utf-8")

    snap1 = WorldStateSnapshot.from_paths(
        "ckpt-1",
        [f1],
        urls={
            "https://example.test": UrlEntry(
                url="https://example.test", content_hash="h1"
            )
        },
        variables={"ENV": "staging"},
    )
    f1.write_text("print('v2')", encoding="utf-8")
    snap2 = WorldStateSnapshot.from_paths("ckpt-2", [f1])

    assert str(f1) in snap1.files
    assert snap1.files[str(f1)].sha256 != snap2.files[str(f1)].sha256
    assert snap1.variables["ENV"] == "staging"
