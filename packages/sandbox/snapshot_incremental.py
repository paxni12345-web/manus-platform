"""Incremental sandbox snapshot engine with chunk+SHA256 deduplication.

Callers: Sandbox manager, snapshot service, and workspace checkpointing.
Constraints: Pure Python content-addressed chunking; zero DB or live S3 calls.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

DEFAULT_CHUNK_SIZE = 64 * 1024


@runtime_checkable
class ChunkStore(Protocol):
    """Content-addressed chunk storage backend."""

    async def has_chunk(self, digest: str) -> bool:
        """Return True if chunk with SHA-256 digest already exists."""
        ...

    async def put_chunk(self, digest: str, data: bytes) -> None:
        """Store raw chunk bytes keyed by SHA-256 digest."""
        ...

    async def get_chunk(self, digest: str) -> bytes:
        """Retrieve raw chunk bytes for SHA-256 digest."""
        ...

    async def delete_chunk(self, digest: str) -> None:
        """Delete an unreferenced chunk by digest."""
        ...


@dataclass(slots=True)
class InMemoryChunkStore:
    """In-memory content-addressed chunk store for tests and local snapshots."""

    chunks: dict[str, bytes] = field(default_factory=dict)

    async def has_chunk(self, digest: str) -> bool:
        return digest in self.chunks

    async def put_chunk(self, digest: str, data: bytes) -> None:
        self.chunks[digest] = data

    async def get_chunk(self, digest: str) -> bytes:
        if digest not in self.chunks:
            raise KeyError(f"Chunk not found: {digest}")
        return self.chunks[digest]

    async def delete_chunk(self, digest: str) -> None:
        self.chunks.pop(digest, None)


@dataclass(frozen=True, slots=True)
class FileSnapshotEntry:
    """Chunk list and metadata for a single file in a snapshot."""

    path: str
    size_bytes: int
    chunk_digests: tuple[str, ...]
    file_sha256: str


@dataclass(frozen=True, slots=True)
class IncrementalSnapshotManifest:
    """Immutable manifest describing an incremental sandbox snapshot."""

    snapshot_id: str
    sandbox_id: str
    parent_snapshot_id: str | None
    files: dict[str, FileSnapshotEntry]
    total_bytes: int
    uploaded_bytes: int
    deduped_bytes: int
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def chunk_bytes(
    data: bytes, chunk_size: int = DEFAULT_CHUNK_SIZE
) -> list[tuple[str, bytes]]:
    """Split data into fixed-size chunks paired with their SHA-256 hex digests."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not data:
        digest = hashlib.sha256(b"").hexdigest()
        return [(digest, b"")]
    result: list[tuple[str, bytes]] = []
    for offset in range(0, len(data), chunk_size):
        piece = data[offset : offset + chunk_size]
        result.append((hashlib.sha256(piece).hexdigest(), piece))
    return result


class IncrementalSnapshotManager:
    """Creates, restores, and garbage-collects deduplicated incremental snapshots."""

    def __init__(
        self,
        store: ChunkStore | None = None,
        *,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
    ) -> None:
        self._store: ChunkStore = store or InMemoryChunkStore()
        self._chunk_size = chunk_size
        self._manifests: dict[str, IncrementalSnapshotManifest] = {}

    async def create_snapshot(
        self,
        snapshot_id: str,
        sandbox_id: str,
        files: dict[str, bytes],
        *,
        parent_snapshot_id: str | None = None,
    ) -> IncrementalSnapshotManifest:
        """Snapshot workspace files, uploading only unseen chunks."""
        entries: dict[str, FileSnapshotEntry] = {}
        total_bytes = 0
        uploaded_bytes = 0
        deduped_bytes = 0

        for rel_path, content in sorted(files.items()):
            total_bytes += len(content)
            file_hash = hashlib.sha256(content).hexdigest()
            digests: list[str] = []
            for digest, piece in chunk_bytes(content, self._chunk_size):
                digests.append(digest)
                if await self._store.has_chunk(digest):
                    deduped_bytes += len(piece)
                else:
                    await self._store.put_chunk(digest, piece)
                    uploaded_bytes += len(piece)
            entries[rel_path] = FileSnapshotEntry(
                path=rel_path,
                size_bytes=len(content),
                chunk_digests=tuple(digests),
                file_sha256=file_hash,
            )

        manifest = IncrementalSnapshotManifest(
            snapshot_id=snapshot_id,
            sandbox_id=sandbox_id,
            parent_snapshot_id=parent_snapshot_id,
            files=entries,
            total_bytes=total_bytes,
            uploaded_bytes=uploaded_bytes,
            deduped_bytes=deduped_bytes,
        )
        self._manifests[snapshot_id] = manifest
        return manifest

    async def restore_snapshot(self, snapshot_id: str) -> dict[str, bytes]:
        """Reassemble all files from chunk storage for snapshot_id."""
        manifest = self._manifests.get(snapshot_id)
        if manifest is None:
            raise KeyError(f"Snapshot not found: {snapshot_id}")
        restored: dict[str, bytes] = {}
        for rel_path, entry in manifest.files.items():
            parts = [await self._store.get_chunk(d) for d in entry.chunk_digests]
            restored[rel_path] = b"".join(parts)
        return restored

    async def delete_snapshot(self, snapshot_id: str) -> list[str]:
        """Remove snapshot manifest and garbage-collect unreferenced chunks."""
        removed = self._manifests.pop(snapshot_id, None)
        if removed is None:
            return []
        referenced: set[str] = set()
        for manifest in self._manifests.values():
            for entry in manifest.files.values():
                referenced.update(entry.chunk_digests)

        deleted_chunks: list[str] = []
        for entry in removed.files.values():
            for digest in entry.chunk_digests:
                if digest not in referenced:
                    await self._store.delete_chunk(digest)
                    deleted_chunks.append(digest)
        return deleted_chunks


__all__ = [
    "ChunkStore",
    "DEFAULT_CHUNK_SIZE",
    "FileSnapshotEntry",
    "InMemoryChunkStore",
    "IncrementalSnapshotManager",
    "IncrementalSnapshotManifest",
    "chunk_bytes",
]
