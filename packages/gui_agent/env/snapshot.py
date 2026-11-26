"""Snapshot and restore store for GUI environments (supports task forking)."""

from __future__ import annotations

from packages.gui_agent.env.base import GuiEnvironment, GuiSnapshot


class SnapshotStore:
    """Manages snapshots across GUI environments for rollback and task forking."""

    def __init__(self) -> None:
        self._snapshots: dict[str, GuiSnapshot] = {}

    async def create_snapshot(
        self, env: GuiEnvironment, *, label: str = ""
    ) -> GuiSnapshot:
        """Capture and store a snapshot from the given environment."""
        snap = await env.snapshot(label=label)
        self._snapshots[snap.snapshot_id] = snap
        return snap

    async def restore_snapshot(
        self, env: GuiEnvironment, snapshot_id: str
    ) -> GuiSnapshot:
        """Restore a stored snapshot into the target environment."""
        snap = self._snapshots.get(snapshot_id)
        if snap is None:
            raise KeyError(f"Snapshot '{snapshot_id}' not found")
        await env.restore(snap)
        return snap

    def get(self, snapshot_id: str) -> GuiSnapshot | None:
        """Retrieve snapshot metadata by ID."""
        return self._snapshots.get(snapshot_id)

    def list_for_env(self, env_id: str) -> tuple[GuiSnapshot, ...]:
        """List all snapshots belonging to an environment."""
        return tuple(snap for snap in self._snapshots.values() if snap.env_id == env_id)

    def delete(self, snapshot_id: str) -> bool:
        """Delete a snapshot from the store."""
        return self._snapshots.pop(snapshot_id, None) is not None
