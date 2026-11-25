"""Tests for incremental copy-on-write snapshot manager."""

from __future__ import annotations

from packages.sandbox.ext2.snapshots.incremental import IncrementalSnapshotManager


def test_fifty_snapshots_keep_storage_near_actual_delta() -> None:
    mgr = IncrementalSnapshotManager()
    base_blob = b"A" * 100_000
    files = {
        "big_asset.bin": base_blob,
        "counter.txt": b"0",
    }
    first = mgr.create_snapshot("task-1", 0, files)
    assert first.file_count == 2

    last_ref = first
    for step in range(1, 50):
        files["counter.txt"] = f"step-{step}".encode()
        last_ref = mgr.create_snapshot("task-1", step, files)

    total_bytes = mgr.total_stored_bytes()
    assert total_bytes < len(base_blob) + 2_000
    restored = mgr.read_files(last_ref.snapshot_id)
    assert restored["big_asset.bin"] == base_blob
    assert restored["counter.txt"] == b"step-49"


def test_deleted_file_is_absent_in_child_snapshot_but_present_in_parent() -> None:
    mgr = IncrementalSnapshotManager()
    s1 = mgr.create_snapshot("task-2", 0, {"a.txt": b"one", "b.txt": b"two"})
    s2 = mgr.create_snapshot("task-2", 1, {"a.txt": b"one"})

    assert mgr.read_files(s1.snapshot_id) == {"a.txt": b"one", "b.txt": b"two"}
    assert mgr.read_files(s2.snapshot_id) == {"a.txt": b"one"}
