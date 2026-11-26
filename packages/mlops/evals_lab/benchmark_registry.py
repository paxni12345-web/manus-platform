"""Benchmark registry (internal/public) with version locking and licenses."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class BenchmarkSource(StrEnum):
    """Origin of an evaluation benchmark."""

    internal = "internal"
    public = "public"


@dataclass(frozen=True, slots=True)
class BenchmarkEntry:
    """Immutable benchmark metadata entry."""

    name: str
    version: str
    source: BenchmarkSource
    license_spdx: str
    dataset_ref: str
    locked: bool = False


class BenchmarkRegistry:
    """Versioned benchmark registry supporting immutable version locking."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], BenchmarkEntry] = {}

    def register(self, entry: BenchmarkEntry) -> None:
        """Register a benchmark version; rejects overwriting a locked version."""
        key = (entry.name, entry.version)
        existing = self._entries.get(key)
        if existing is not None and existing.locked:
            raise ValueError(
                f"Benchmark {entry.name!r} version {entry.version!r} is locked"
            )
        if existing is not None:
            raise ValueError(
                f"Benchmark {entry.name!r} version {entry.version!r} already exists"
            )
        self._entries[key] = entry

    def lock_version(self, name: str, version: str) -> BenchmarkEntry:
        """Lock `(name, version)` so it is permanently pinned and immutable."""
        key = (name, version)
        if key not in self._entries:
            raise KeyError(f"Benchmark {name!r} version {version!r} not found")
        cur = self._entries[key]
        locked = BenchmarkEntry(
            name=cur.name,
            version=cur.version,
            source=cur.source,
            license_spdx=cur.license_spdx,
            dataset_ref=cur.dataset_ref,
            locked=True,
        )
        self._entries[key] = locked
        return locked

    def get(self, name: str, version: str) -> BenchmarkEntry:
        """Fetch a benchmark entry by `(name, version)`."""
        key = (name, version)
        if key not in self._entries:
            raise KeyError(f"Benchmark {name!r} version {version!r} not found")
        return self._entries[key]

    def list_versions(self, name: str) -> tuple[str, ...]:
        """List all registered versions for `name`."""
        return tuple(ver for (bname, ver) in self._entries if bname == name)
