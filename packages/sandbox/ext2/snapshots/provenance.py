"""File provenance tracking mapping files to creating/modifying step and tool."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from packages.contracts.common import utc_now


class ProvenanceAction(StrEnum):
    """Mutation type recorded for a sandbox file."""

    created = "created"
    modified = "modified"
    deleted = "deleted"


@dataclass(frozen=True, slots=True)
class ProvenanceRecord:
    """Single mutation event for a file path."""

    path: str
    action: ProvenanceAction
    step_seq: int
    tool_name: str
    snapshot_id: str | None = None
    recorded_at: datetime = utc_now()


@dataclass(frozen=True, slots=True)
class FileProvenance:
    """Summary of a file's origin and full mutation history."""

    path: str
    creator: ProvenanceRecord | None
    last_modifier: ProvenanceRecord | None
    history: tuple[ProvenanceRecord, ...]


class ProvenanceTracker:
    """Track which step and tool created, modified, or deleted each file."""

    def __init__(self) -> None:
        self._by_path: dict[str, list[ProvenanceRecord]] = {}

    def record(
        self,
        path: str,
        *,
        action: ProvenanceAction,
        step_seq: int,
        tool_name: str,
        snapshot_id: str | None = None,
        recorded_at: datetime | None = None,
    ) -> ProvenanceRecord:
        """Record a provenance event for a file path."""
        entry = ProvenanceRecord(
            path=path,
            action=action,
            step_seq=step_seq,
            tool_name=tool_name,
            snapshot_id=snapshot_id,
            recorded_at=recorded_at or utc_now(),
        )
        self._by_path.setdefault(path, []).append(entry)
        return entry

    def get_file_provenance(self, path: str) -> FileProvenance:
        """Query the creator, last modifier, and full history of a file."""
        records = tuple(self._by_path.get(path, ()))
        creator = next(
            (r for r in records if r.action is ProvenanceAction.created),
            records[0] if records else None,
        )
        last_modifier = records[-1] if records else None
        return FileProvenance(
            path=path,
            creator=creator,
            last_modifier=last_modifier,
            history=records,
        )

    def files_by_tool(self, tool_name: str) -> list[str]:
        """Return sorted file paths touched by a given tool."""
        return sorted(
            path
            for path, records in self._by_path.items()
            if any(r.tool_name == tool_name for r in records)
        )

    def files_at_step(self, step_seq: int) -> list[str]:
        """Return sorted file paths mutated at a specific step sequence."""
        return sorted(
            path
            for path, records in self._by_path.items()
            if any(r.step_seq == step_seq for r in records)
        )
