"""Unit tests for WorkspaceSnapshotManager storage, exclusions, restore, and caps.

Targets: packages/sandbox/snapshot.py with FakeProvider, stores, and DB repo.
Invariants: Snapshot->restore recovers files; skips caches; size cap & missing fail.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from packages.config import Settings
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxSpec, SandboxStatus
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.sandbox.providers.fake import FakeProvider
from packages.sandbox.snapshot import (
    InMemorySnapshotStore,
    LocalSnapshotStore,
    WorkspaceSnapshotManager,
)

pytestmark = pytest.mark.unit


async def test_snapshot_and_restore_round_trip_with_db_attach(
    test_settings: Settings, db_session: AsyncSession
) -> None:
    """Snapshotting a sandbox uploads excluded archive, updates DB key, and restores."""
    provider = FakeProvider(settings=test_settings)
    repo = SandboxRepository(db_session)
    store = InMemorySnapshotStore()
    mgr = WorkspaceSnapshotManager(store=store, lease_store=repo)

    spec = SandboxSpec(image="manus-sandbox:test")
    try:
        sb1 = await provider.create("task_snap", spec)
        await repo.create(
            sandbox_id=str(sb1.id),
            task_id="task_snap",
            provider="fake",
            external_id=sb1.external_id,
            status=SandboxStatus.ready,
            endpoint=sb1.endpoint,
        )
        workdir1 = provider.get_workdir(str(sb1.id))
        (workdir1 / "project").mkdir()
        (workdir1 / "project" / "hello.txt").write_text("saved-state", encoding="utf-8")
        (workdir1 / "node_modules").mkdir()
        (workdir1 / "node_modules" / "lib.js").write_text("skip", encoding="utf-8")
        (workdir1 / ".git").mkdir()
        (workdir1 / ".git" / "HEAD").write_text("ref", encoding="utf-8")

        result = await mgr.snapshot_directory(
            str(sb1.id), workdir1, task_id="task_snap"
        )
        assert result.file_count == 1
        assert await store.exists(result.snapshot_key)

        row = await repo.get(str(sb1.id))
        assert row is not None and row.snapshot_key == result.snapshot_key

        sb2 = await provider.create("task_snap_resume", spec)
        workdir2 = provider.get_workdir(str(sb2.id))
        restored = await mgr.restore_directory(result.snapshot_key, workdir2)
        assert restored.file_count == 1
        assert (workdir2 / "project" / "hello.txt").read_text(encoding="utf-8") == (
            "saved-state"
        )
        assert not (workdir2 / "node_modules").exists()
        assert not (workdir2 / ".git").exists()
    finally:
        provider.cleanup_all()


async def test_snapshot_size_cap_and_local_store_round_trip(tmp_path: Path) -> None:
    """Oversized workspaces fail cleanly; LocalSnapshotStore reads/deletes archives."""
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "data.bin").write_bytes(b"A" * 4096)

    store = LocalSnapshotStore(tmp_path / "objstore")
    capped_mgr = WorkspaceSnapshotManager(store=store, max_snapshot_bytes=128)
    with pytest.raises(AppError) as cap_exc:
        await capped_mgr.snapshot_directory("sb-cap", ws, attach_db=False)
    assert cap_exc.value.code == ErrorCode.VALIDATION_ERROR
    assert "exceeds" in cap_exc.value.message

    full_mgr = WorkspaceSnapshotManager(store=store, max_snapshot_bytes=1024 * 1024)
    snap = await full_mgr.snapshot_directory("sb-ok", ws, attach_db=False)
    assert await store.exists(snap.snapshot_key)

    restore_dir = tmp_path / "restored"
    await full_mgr.restore_directory(snap.snapshot_key, restore_dir)
    assert (restore_dir / "data.bin").read_bytes() == b"A" * 4096

    assert await store.delete(snap.snapshot_key) is True
    with pytest.raises(AppError) as missing_exc:
        await full_mgr.restore_directory(snap.snapshot_key, restore_dir)
    assert missing_exc.value.code == ErrorCode.NOT_FOUND_FILE
