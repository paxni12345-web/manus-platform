"""Filesystem diff engine between two snapshots with binary redaction."""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from enum import StrEnum


class DiffKind(StrEnum):
    """Classification of a file change between two snapshots."""

    added = "added"
    deleted = "deleted"
    modified = "modified"


@dataclass(frozen=True, slots=True)
class DiffEntry:
    """Single file diff entry with optional unified text diff."""

    path: str
    kind: DiffKind
    is_binary: bool
    old_size: int
    new_size: int
    text_diff: str | None = None


@dataclass(frozen=True, slots=True)
class SnapshotDiff:
    """Complete diff summary between two snapshot file maps."""

    entries: tuple[DiffEntry, ...]

    @property
    def added_paths(self) -> list[str]:
        return [e.path for e in self.entries if e.kind is DiffKind.added]

    @property
    def deleted_paths(self) -> list[str]:
        return [e.path for e in self.entries if e.kind is DiffKind.deleted]

    @property
    def modified_paths(self) -> list[str]:
        return [e.path for e in self.entries if e.kind is DiffKind.modified]


def is_binary_bytes(data: bytes) -> bool:
    """Detect whether bytes represent binary content (NUL byte or invalid UTF-8)."""
    if b"\x00" in data:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def diff_snapshots(
    before: dict[str, bytes],
    after: dict[str, bytes],
) -> SnapshotDiff:
    """Compute added, deleted, and modified entries between two file maps."""
    entries: list[DiffEntry] = []
    all_paths = sorted(set(before) | set(after))
    for path in all_paths:
        old_bytes = before.get(path)
        new_bytes = after.get(path)
        if old_bytes is None and new_bytes is not None:
            binary = is_binary_bytes(new_bytes)
            text_diff = (
                None if binary else _unified_diff(path, "", new_bytes.decode("utf-8"))
            )
            entries.append(
                DiffEntry(
                    path=path,
                    kind=DiffKind.added,
                    is_binary=binary,
                    old_size=0,
                    new_size=len(new_bytes),
                    text_diff=text_diff,
                )
            )
        elif old_bytes is not None and new_bytes is None:
            binary = is_binary_bytes(old_bytes)
            text_diff = (
                None if binary else _unified_diff(path, old_bytes.decode("utf-8"), "")
            )
            entries.append(
                DiffEntry(
                    path=path,
                    kind=DiffKind.deleted,
                    is_binary=binary,
                    old_size=len(old_bytes),
                    new_size=0,
                    text_diff=text_diff,
                )
            )
        elif old_bytes is not None and new_bytes is not None and old_bytes != new_bytes:
            binary = is_binary_bytes(old_bytes) or is_binary_bytes(new_bytes)
            text_diff = (
                None
                if binary
                else _unified_diff(
                    path,
                    old_bytes.decode("utf-8"),
                    new_bytes.decode("utf-8"),
                )
            )
            entries.append(
                DiffEntry(
                    path=path,
                    kind=DiffKind.modified,
                    is_binary=binary,
                    old_size=len(old_bytes),
                    new_size=len(new_bytes),
                    text_diff=text_diff,
                )
            )
    return SnapshotDiff(entries=tuple(entries))


def format_diff(diff: SnapshotDiff) -> str:
    """Render a human-readable diff summary without printing binary payloads."""
    lines: list[str] = []
    for entry in diff.entries:
        if entry.is_binary:
            lines.append(
                f"{entry.kind.value.upper()} {entry.path}: "
                f"[binary content omitted; {entry.old_size} -> {entry.new_size} bytes]"
            )
        elif entry.text_diff:
            lines.append(entry.text_diff.rstrip("\n"))
    return "\n".join(lines)


def _unified_diff(path: str, old_text: str, new_text: str) -> str:
    return "".join(
        difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
        )
    )
