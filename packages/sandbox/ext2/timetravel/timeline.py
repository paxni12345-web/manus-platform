"""Time-travel timeline mapping step sequences, snapshots, and events."""

from __future__ import annotations

from packages.contracts.sandbox_ext2 import TimelineEntry


class TaskTimeline:
    """Append-only timeline indexing steps to snapshot and event IDs."""

    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        self._entries: list[TimelineEntry] = []

    def record_step(
        self,
        *,
        step_seq: int,
        event_id: str,
        snapshot_id: str,
        branch_id: str | None = None,
        tool_name: str = "",
        label: str = "",
    ) -> TimelineEntry:
        """Append a step->snapshot->event entry to the timeline."""
        entry = TimelineEntry(
            step_seq=step_seq,
            event_id=event_id,
            snapshot_id=snapshot_id,
            branch_id=branch_id,
            tool_name=tool_name,
            label=label,
        )
        self._entries.append(entry)
        self._entries.sort(key=lambda e: (e.step_seq, e.created_at))
        return entry

    def get_step(
        self,
        step_seq: int,
        *,
        branch_id: str | None = None,
    ) -> TimelineEntry | None:
        """Jump to any step that has a recorded snapshot."""
        for entry in reversed(self._entries):
            if entry.step_seq == step_seq and (
                branch_id is None or entry.branch_id == branch_id
            ):
                return entry
        return None

    def list_entries(self, *, branch_id: str | None = None) -> list[TimelineEntry]:
        """Return ordered timeline entries, optionally filtered by branch."""
        if branch_id is None:
            return list(self._entries)
        return [e for e in self._entries if e.branch_id == branch_id]

    def latest(self, *, branch_id: str | None = None) -> TimelineEntry | None:
        """Return the most recent timeline entry."""
        entries = self.list_entries(branch_id=branch_id)
        return entries[-1] if entries else None
