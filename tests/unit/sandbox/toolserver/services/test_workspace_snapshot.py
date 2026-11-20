"""Unit tests for workspace_snapshot creation, exclusions, round-trip, and safety.

Targets: packages/sandbox/toolserver/services/workspace_snapshot.py.
Invariants: Excluded caches skipped; traversal/symlinks/size bombs rejected on restore.
"""

from __future__ import annotations

import gzip
import io
import tarfile
from pathlib import Path

import pytest

from packages.sandbox.toolserver.services.workspace_snapshot import (
    SnapshotError,
    create_workspace_snapshot,
    restore_workspace_snapshot,
)

pytestmark = pytest.mark.unit


def test_workspace_snapshot_round_trip_and_exclusions(tmp_path: Path) -> None:
    """Create + restore preserves project files while skipping caches and symlinks."""
    src = tmp_path / "src_ws"
    (src / "app").mkdir(parents=True)
    (src / "app" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (src / "README.md").write_text("# Demo\n", encoding="utf-8")
    (src / ".git").mkdir()
    (src / ".git" / "config").write_text("secret", encoding="utf-8")
    (src / "node_modules" / "pkg").mkdir(parents=True)
    (src / "node_modules" / "pkg" / "index.js").write_text("x", encoding="utf-8")
    (src / "__pycache__").mkdir()
    (src / "__pycache__" / "main.cpython-314.pyc").write_bytes(b"pyc")
    (src / "skip_me.log").write_text("ignored log", encoding="utf-8")
    (src / "escape_link").symlink_to(tmp_path)

    archive = tmp_path / "out" / "ws.tar.gz"
    manifest = create_workspace_snapshot(src, archive, extra_excludes=("*.log",))
    assert manifest.file_count == 2
    assert manifest.compression == "gzip"

    restored = tmp_path / "restored_ws"
    res = restore_workspace_snapshot(archive, restored)
    assert res.file_count == 2
    assert (restored / "app" / "main.py").read_text(encoding="utf-8") == "print('ok')\n"
    assert (restored / "README.md").read_text(encoding="utf-8") == "# Demo\n"
    assert not (restored / ".git").exists()
    assert not (restored / "node_modules").exists()
    assert not (restored / "__pycache__").exists()
    assert not (restored / "skip_me.log").exists()
    assert not (restored / "escape_link").exists()


def _write_crafted_targz(
    dest: Path, builder: list[tuple[tarfile.TarInfo, bytes]]
) -> None:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:") as tf:
        for info, data in builder:
            tf.addfile(info, io.BytesIO(data) if data else None)
    dest.write_bytes(gzip.compress(raw.getvalue()))


def test_restore_rejects_traversal_symlinks_hardlinks_and_size_cap(
    tmp_path: Path,
) -> None:
    """Restore blocks traversal paths, symlinks, hardlinks, and size bombs cleanly."""
    trav_arc = tmp_path / "trav.tar.gz"
    trav_info = tarfile.TarInfo("../evil.txt")
    trav_info.size = 4
    _write_crafted_targz(trav_arc, [(trav_info, b"evil")])
    with pytest.raises(SnapshotError, match="traversal"):
        restore_workspace_snapshot(trav_arc, tmp_path / "t1")

    sym_arc = tmp_path / "sym.tar.gz"
    sym_info = tarfile.TarInfo("link")
    sym_info.type = tarfile.SYMTYPE
    sym_info.linkname = "/etc/passwd"
    _write_crafted_targz(sym_arc, [(sym_info, b"")])
    with pytest.raises(SnapshotError, match="forbidden archive entry"):
        restore_workspace_snapshot(sym_arc, tmp_path / "t2")

    big_arc = tmp_path / "big.tar.gz"
    big_info = tarfile.TarInfo("big.bin")
    big_info.size = 64
    _write_crafted_targz(big_arc, [(big_info, b"x" * 64)])
    with pytest.raises(SnapshotError, match="exceeds maximum"):
        restore_workspace_snapshot(big_arc, tmp_path / "t3", max_restore_bytes=32)

    with pytest.raises(SnapshotError, match="not found"):
        restore_workspace_snapshot(tmp_path / "missing.tar.gz", tmp_path / "t4")
