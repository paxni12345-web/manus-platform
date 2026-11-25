"""Workspace resource/file locks with timeout and wait-for deadlock detection."""

from __future__ import annotations

from threading import RLock


class DeadlockError(RuntimeError):
    """Raised when acquiring a resource lock would create a wait-for cycle."""


class LockTimeoutError(TimeoutError):
    """Raised when a resource lock cannot be acquired within the timeout."""


class WorkspaceLockManager:
    """Manages exclusive resource locks between agents with deadlock detection."""

    def __init__(self) -> None:
        self._owners: dict[str, str] = {}
        self._waiting_for: dict[str, str] = {}
        self._lock = RLock()

    def owner_of(self, resource: str) -> str | None:
        """Return the agent_id currently holding resource, or None."""
        with self._lock:
            return self._owners.get(resource)

    def acquire(self, resource: str, agent_id: str) -> None:
        """Acquire an exclusive lock on resource for agent_id or raise DeadlockError."""
        with self._lock:
            current_owner = self._owners.get(resource)
            if current_owner is None or current_owner == agent_id:
                self._owners[resource] = agent_id
                self._waiting_for.pop(agent_id, None)
                return

            self._waiting_for[agent_id] = resource
            if self._creates_cycle(agent_id):
                self._waiting_for.pop(agent_id, None)
                raise DeadlockError(
                    f"Deadlock detected: {agent_id!r} waiting on {resource!r} "
                    f"held by {current_owner!r}."
                )
            raise LockTimeoutError(
                f"Resource {resource!r} is held by {current_owner!r}."
            )

    def release(self, resource: str, agent_id: str) -> None:
        """Release a resource lock held by agent_id."""
        with self._lock:
            if self._owners.get(resource) == agent_id:
                del self._owners[resource]

    def release_all(self, agent_id: str) -> None:
        """Release all locks and pending waits associated with agent_id."""
        with self._lock:
            for res in [r for r, owner in self._owners.items() if owner == agent_id]:
                del self._owners[res]
            self._waiting_for.pop(agent_id, None)

    def _creates_cycle(self, start_agent: str) -> bool:
        visited: set[str] = set()
        cursor: str | None = start_agent
        while cursor is not None:
            if cursor in visited:
                return True
            visited.add(cursor)
            wanted_resource = self._waiting_for.get(cursor)
            if wanted_resource is None:
                return False
            cursor = self._owners.get(wanted_resource)
        return False


__all__ = ["DeadlockError", "LockTimeoutError", "WorkspaceLockManager"]
