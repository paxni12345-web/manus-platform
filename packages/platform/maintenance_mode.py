"""Read-only maintenance mode state store with user-facing notice.

Callers: API maintenance middleware and admin system endpoints.
Constraints: Allows read requests (GET/HEAD/OPTIONS) while blocking writes.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MaintenanceState:
    """Current platform maintenance mode configuration."""

    enabled: bool = False
    message: str = "System is under scheduled maintenance (read-only mode)."


class MaintenanceMode:
    """In-memory / Redis-backed maintenance mode state controller."""

    def __init__(self, initial: MaintenanceState | None = None) -> None:
        self._state = initial or MaintenanceState()

    async def is_enabled(self) -> bool:
        """Return True when maintenance mode is active."""
        return self._state.enabled

    async def get_state(self) -> MaintenanceState:
        """Return current MaintenanceState."""
        return self._state

    async def set_enabled(self, enabled: bool, *, message: str | None = None) -> None:
        """Toggle maintenance mode and optionally update the banner message."""
        self._state.enabled = enabled
        if message is not None:
            self._state.message = message


__all__ = ["MaintenanceMode", "MaintenanceState"]
