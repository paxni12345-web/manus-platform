"""Memory visibility scopes (user, org, task) and owner key resolution.

Callers: memory access_control, store, retrieval, and MemoryService.
Constraints: Pure contracts + stdlib; enforces non-empty owner_id per scope.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.memory import MemoryScope


@dataclass(frozen=True, slots=True)
class ScopeContext:
    """Resolved principal and target scope for memory operations."""

    user_id: str
    org_id: str | None = None
    task_id: str | None = None

    def owner_id_for(self, scope: MemoryScope) -> str:
        """Return the canonical owner_id for the requested MemoryScope."""
        if scope == MemoryScope.user:
            if not self.user_id.strip():
                raise ValueError("user_id is required for user memory scope")
            return self.user_id
        if scope == MemoryScope.org:
            if not self.org_id or not self.org_id.strip():
                raise ValueError("org_id is required for org memory scope")
            return self.org_id
        if not self.task_id or not self.task_id.strip():
            raise ValueError("task_id is required for task memory scope")
        return self.task_id

    def visible_owners(self) -> list[tuple[MemoryScope, str]]:
        """Return all (scope, owner_id) pairs visible to this context."""
        pairs: list[tuple[MemoryScope, str]] = [(MemoryScope.user, self.user_id)]
        if self.org_id:
            pairs.append((MemoryScope.org, self.org_id))
        if self.task_id:
            pairs.append((MemoryScope.task, self.task_id))
        return pairs


__all__ = ["ScopeContext"]
