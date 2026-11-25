"""Tests for snapshot store TTL and task deletion."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.contracts.sandbox_ext2 import SnapshotRef
from packages.sandbox.ext2.snapshots.store import SnapshotStore


def test_delete_task_removes_all_task_snapshots() -> None:
    store = SnapshotStore()
    ref1 = SnapshotRef(task_id="task-a", step_seq=0, storage_key="cow://task-a/0")
    ref2 = SnapshotRef(task_id="task-a", step_seq=1, storage_key="cow://task-a/1")
    other = SnapshotRef(task_id="task-b", step_seq=0, storage_key="cow://task-b/0")

    store.put(ref1, owner_id="user-1")
    store.put(ref2, owner_id="user-1")
    store.put(other, owner_id="user-2")

    removed = store.delete_task("task-a")
    assert removed == 2
    assert store.get(ref1.snapshot_id) is None
    assert store.get(ref2.snapshot_id) is None
    assert store.list_by_task("task-a") == []
    assert store.get(other.snapshot_id) is not None


def test_snapshot_expires_after_ttl() -> None:
    store = SnapshotStore(default_ttl_seconds=60)
    t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    ref = SnapshotRef(task_id="task-ttl", step_seq=0, storage_key="cow://task-ttl/0")
    store.put(ref, owner_id="user-1", now=t0)

    assert store.get(ref.snapshot_id, now=t0 + timedelta(seconds=30)) is not None
    assert store.get(ref.snapshot_id, now=t0 + timedelta(seconds=61)) is None
