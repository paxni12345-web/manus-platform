"""Memory isolation boundary ensuring subagents only see delegated context."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


class MemoryIsolationError(PermissionError):
    """Raised when a subagent attempts to access non-delegated parent/user memory."""


class ScopedMemoryView:
    """Read-only view exposing only explicitly delegated keys to a subagent."""

    def __init__(self, agent_id: str, allowed_data: dict[str, Any]) -> None:
        self.agent_id = agent_id
        self._data: dict[str, Any] = dict(allowed_data)

    def keys(self) -> list[str]:
        """Return the list of keys visible to this subagent."""
        return sorted(self._data)

    def get(self, key: str) -> Any:
        """Read a delegated key or raise MemoryIsolationError for anything else."""
        if key not in self._data:
            raise MemoryIsolationError(
                f"Agent {self.agent_id!r} cannot access memory key {key!r}."
            )
        return self._data[key]


class MemoryIsolationBoundary:
    """Partitions parent/user memory into least-privilege ScopedMemoryViews."""

    def __init__(self, parent_memory: dict[str, Any]) -> None:
        self._parent_memory = dict(parent_memory)

    def delegate(
        self,
        *,
        agent_id: str,
        allowed_keys: Iterable[str],
    ) -> ScopedMemoryView:
        """Create a ScopedMemoryView containing only allowed_keys present in parent."""
        scoped = {
            key: self._parent_memory[key]
            for key in allowed_keys
            if key in self._parent_memory
        }
        return ScopedMemoryView(agent_id=agent_id, allowed_data=scoped)


__all__ = ["MemoryIsolationBoundary", "MemoryIsolationError", "ScopedMemoryView"]
