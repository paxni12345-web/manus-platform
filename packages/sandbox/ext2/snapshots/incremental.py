"""Layered copy-on-write incremental snapshot manager."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from packages.contracts.common import new_ulid
from packages.contracts.sandbox_ext2 import SnapshotRef


@dataclass(frozen=True, slots=True)
class LayerBlob:
    """Content-addressed blob storing file bytes once across layers."""

    digest: str
    content: bytes
    size_bytes: int


@dataclass(slots=True)
class SnapshotLayer:
    """Delta layer referencing a parent layer and changed/deleted paths."""

    ref: SnapshotRef
    changed_files: dict[str, str] = field(default_factory=dict)
    deleted_paths: set[str] = field(default_factory=set)
    delta_bytes: int = 0


class IncrementalSnapshotManager:
    """Manage copy-on-write layered snapshots with content deduplication."""

    def __init__(self) -> None:
        self._blobs: dict[str, LayerBlob] = {}
        self._layers: dict[str, SnapshotLayer] = {}
        self._latest_by_task: dict[str, str] = {}

    def create_snapshot(
        self,
        task_id: str,
        step_seq: int,
        files: dict[str, bytes],
        *,
        parent_snapshot_id: str | None = None,
    ) -> SnapshotRef:
        """Create a copy-on-write snapshot storing only changed blobs."""
        base_id = parent_snapshot_id or self._latest_by_task.get(task_id)
        base_manifest = self.materialize(base_id) if base_id is not None else {}

        changed: dict[str, str] = {}
        delta_bytes = 0

        for path, data in files.items():
            digest = hashlib.sha256(data).hexdigest()
            prev_digest = base_manifest.get(path)
            if prev_digest == digest:
                continue
            changed[path] = digest
            if digest not in self._blobs:
                self._blobs[digest] = LayerBlob(
                    digest=digest,
                    content=data,
                    size_bytes=len(data),
                )
                delta_bytes += len(data)

        deleted = {path for path in base_manifest if path not in files}
        snapshot_id = new_ulid()
        ref = SnapshotRef(
            snapshot_id=snapshot_id,
            task_id=task_id,
            step_seq=step_seq,
            storage_key=f"cow://{task_id}/{step_seq}/{snapshot_id}",
            parent_snapshot_id=base_id,
            size_bytes=delta_bytes,
            file_count=len(files),
        )
        self._layers[snapshot_id] = SnapshotLayer(
            ref=ref,
            changed_files=changed,
            deleted_paths=deleted,
            delta_bytes=delta_bytes,
        )
        self._latest_by_task[task_id] = snapshot_id
        return ref

    def materialize(self, snapshot_id: str) -> dict[str, str]:
        """Reconstruct full path->digest manifest at a given snapshot."""
        chain: list[SnapshotLayer] = []
        current_id: str | None = snapshot_id
        while current_id is not None:
            layer = self._layers.get(current_id)
            if layer is None:
                raise KeyError(f"Unknown snapshot_id: {current_id}")
            chain.append(layer)
            current_id = layer.ref.parent_snapshot_id

        manifest: dict[str, str] = {}
        for layer in reversed(chain):
            for path in layer.deleted_paths:
                manifest.pop(path, None)
            manifest.update(layer.changed_files)
        return manifest

    def read_files(self, snapshot_id: str) -> dict[str, bytes]:
        """Materialize full path->bytes content for a snapshot."""
        manifest = self.materialize(snapshot_id)
        return {path: self._blobs[digest].content for path, digest in manifest.items()}

    def total_stored_bytes(self) -> int:
        """Return total deduplicated bytes stored across all blobs."""
        return sum(blob.size_bytes for blob in self._blobs.values())

    def get_layer(self, snapshot_id: str) -> SnapshotLayer:
        """Return the raw layer metadata for a snapshot."""
        layer = self._layers.get(snapshot_id)
        if layer is None:
            raise KeyError(f"Unknown snapshot_id: {snapshot_id}")
        return layer
