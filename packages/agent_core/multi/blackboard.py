"""Shared versioned blackboard with optimistic concurrency and role write ACLs."""

from __future__ import annotations

from collections.abc import Iterable
from threading import RLock
from typing import Any

from packages.contracts.common import utc_now
from packages.contracts.multi import BlackboardEntry, RoleSpec


class BlackboardAccessError(PermissionError):
    """Raised when an agent role lacks permission to read or write the blackboard."""


class BlackboardConflictError(ValueError):
    """Raised on optimistic version mismatch during a blackboard write."""


class Blackboard:
    """In-memory versioned key-value store shared across a multi-agent team."""

    def __init__(
        self,
        *,
        writable_roles: Iterable[str] | None = None,
        readable_roles: Iterable[str] | None = None,
    ) -> None:
        self._entries: dict[str, BlackboardEntry] = {}
        self._writable_roles: set[str] | None = (
            set(writable_roles) if writable_roles is not None else None
        )
        self._readable_roles: set[str] | None = (
            set(readable_roles) if readable_roles is not None else None
        )
        self._lock = RLock()

    @classmethod
    def from_roles(cls, roles: Iterable[RoleSpec]) -> Blackboard:
        """Build a blackboard whose write ACL is derived from RoleSpec flags."""
        writable = [role.name for role in roles if role.can_write_blackboard]
        return cls(writable_roles=writable)

    def can_write(self, role: str) -> bool:
        """Return True if the given role is permitted to write entries."""
        if self._writable_roles is None:
            return True
        return role in self._writable_roles

    def can_read(self, role: str) -> bool:
        """Return True if the given role is permitted to read entries."""
        if self._readable_roles is None:
            return True
        return role in self._readable_roles

    def grant_write(self, role: str) -> None:
        """Grant write permission to a role."""
        with self._lock:
            if self._writable_roles is None:
                self._writable_roles = {role}
            else:
                self._writable_roles.add(role)

    def read(
        self, key: str, *, reader_role: str | None = None
    ) -> BlackboardEntry | None:
        """Read a blackboard entry, enforcing read ACL if reader_role is given."""
        with self._lock:
            if reader_role is not None and not self.can_read(reader_role):
                raise BlackboardAccessError(
                    f"Role {reader_role!r} is not permitted to read blackboard."
                )
            entry = self._entries.get(key)
            return entry.model_copy(deep=True) if entry is not None else None

    def write(
        self,
        *,
        key: str,
        value: Any,
        author_agent_id: str,
        author_role: str,
        category: str = "fact",
        expected_version: int | None = None,
    ) -> BlackboardEntry:
        """Write or update a key with optimistic version check and role write ACL."""
        with self._lock:
            if not self.can_write(author_role):
                raise BlackboardAccessError(
                    f"Role {author_role!r} is not permitted to write to blackboard."
                )
            existing = self._entries.get(key)
            if existing is None:
                if expected_version not in (None, 0):
                    raise BlackboardConflictError(
                        f"Key {key!r} missing; expected_version={expected_version}."
                    )
                next_version = 1
            else:
                if expected_version != existing.version:
                    raise BlackboardConflictError(
                        f"Version conflict on {key!r}: expected {expected_version}, "
                        f"actual {existing.version}."
                    )
                next_version = existing.version + 1

            entry = BlackboardEntry(
                key=key,
                value=value,
                version=next_version,
                author_agent_id=author_agent_id,
                author_role=author_role,
                category=category,
                updated_at=utc_now(),
            )
            self._entries[key] = entry
            return entry.model_copy(deep=True)

    def list_entries(
        self,
        *,
        category: str | None = None,
        reader_role: str | None = None,
    ) -> list[BlackboardEntry]:
        """List all entries, optionally filtered by category."""
        with self._lock:
            if reader_role is not None and not self.can_read(reader_role):
                raise BlackboardAccessError(
                    f"Role {reader_role!r} is not permitted to read blackboard."
                )
            items = [
                entry.model_copy(deep=True)
                for entry in self._entries.values()
                if category is None or entry.category == category
            ]
            return sorted(items, key=lambda item: item.key)


__all__ = ["Blackboard", "BlackboardAccessError", "BlackboardConflictError"]
