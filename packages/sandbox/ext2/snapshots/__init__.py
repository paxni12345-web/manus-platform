"""Layered copy-on-write snapshot subsystem for ext2 sandboxes."""

from __future__ import annotations

from packages.sandbox.ext2.snapshots.diff_engine import (
    DiffEntry,
    DiffKind,
    SnapshotDiff,
    diff_snapshots,
    format_diff,
)
from packages.sandbox.ext2.snapshots.incremental import (
    IncrementalSnapshotManager,
    LayerBlob,
    SnapshotLayer,
)
from packages.sandbox.ext2.snapshots.provenance import (
    FileProvenance,
    ProvenanceRecord,
    ProvenanceTracker,
)
from packages.sandbox.ext2.snapshots.store import SnapshotStore

__all__ = [
    "DiffEntry",
    "DiffKind",
    "FileProvenance",
    "IncrementalSnapshotManager",
    "LayerBlob",
    "ProvenanceRecord",
    "ProvenanceTracker",
    "SnapshotDiff",
    "SnapshotLayer",
    "SnapshotStore",
    "diff_snapshots",
    "format_diff",
]
