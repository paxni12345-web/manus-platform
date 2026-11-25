"""Unit tests for incremental sandbox snapshot deduplication and restore."""

from __future__ import annotations

import pytest

from packages.sandbox.snapshot_incremental import (
    IncrementalSnapshotManager,
    InMemoryChunkStore,
    chunk_bytes,
)


def test_chunk_bytes_splits_and_validates() -> None:
    assert len(chunk_bytes(b"")) == 1
    chunks = chunk_bytes(b"abcdef", chunk_size=2)
    assert [piece for _, piece in chunks] == [b"ab", b"cd", b"ef"]
    with pytest.raises(ValueError):
        chunk_bytes(b"a", chunk_size=0)


async def test_second_snapshot_is_smaller_and_restores_completely() -> None:
    store = InMemoryChunkStore()
    mgr = IncrementalSnapshotManager(store=store, chunk_size=16)

    v1_files = {
        "a.txt": (b"A" * 16) + (b"B" * 16),
        "b.bin": (b"C" * 16) + (b"D" * 16),
    }
    snap1 = await mgr.create_snapshot("snap-1", "sbx-1", v1_files)
    assert snap1.uploaded_bytes == 64
    assert snap1.deduped_bytes == 0

    # Modify only b.bin's second chunk; a.txt and first chunk of b.bin are deduped.
    v2_files = {
        "a.txt": (b"A" * 16) + (b"B" * 16),
        "b.bin": (b"C" * 16) + (b"E" * 16),
    }
    snap2 = await mgr.create_snapshot(
        "snap-2", "sbx-1", v2_files, parent_snapshot_id="snap-1"
    )
    assert snap2.uploaded_bytes == 16
    assert snap2.uploaded_bytes < snap1.uploaded_bytes
    assert snap2.deduped_bytes == 48

    assert await mgr.restore_snapshot("snap-1") == v1_files
    assert await mgr.restore_snapshot("snap-2") == v2_files

    # Deleting snap-1 keeps shared chunks still referenced by snap-2.
    deleted_1 = await mgr.delete_snapshot("snap-1")
    assert len(deleted_1) == 1
    assert await mgr.restore_snapshot("snap-2") == v2_files

    await mgr.delete_snapshot("snap-2")
    assert store.chunks == {}
    with pytest.raises(KeyError):
        await mgr.restore_snapshot("snap-2")
