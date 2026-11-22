"""Global emergency kill switch for tasks, tools, and connectors.

Callers: API task creation, worker runner, and admin system endpoints.
Constraints: Supports disabling task creation, specific tools, or all connectors.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class KillSwitchState:
    """Global emergency kill switch state."""

    disable_new_tasks: bool = False
    disable_all_connectors: bool = False
    disabled_tools: set[str] = field(default_factory=set)
    reason: str = ""


class KillSwitch:
    """Async kill switch coordinator shared across API and workers."""

    def __init__(self, initial: KillSwitchState | None = None) -> None:
        self._state = initial or KillSwitchState()

    async def get_state(self) -> KillSwitchState:
        """Return current kill switch state."""
        return self._state

    async def set_new_tasks_disabled(self, disabled: bool, *, reason: str = "") -> None:
        """Enable or disable creation of new tasks globally."""
        self._state.disable_new_tasks = disabled
        self._state.reason = reason

    async def set_connectors_disabled(
        self, disabled: bool, *, reason: str = ""
    ) -> None:
        """Enable or disable all external connectors globally."""
        self._state.disable_all_connectors = disabled
        self._state.reason = reason

    async def set_tool_disabled(self, tool_name: str, *, disabled: bool) -> None:
        """Disable or re-enable a specific tool globally."""
        if disabled:
            self._state.disabled_tools.add(tool_name)
        else:
            self._state.disabled_tools.discard(tool_name)

    async def is_task_creation_allowed(self) -> bool:
        """Return False when global new-task kill switch is engaged."""
        return not self._state.disable_new_tasks

    async def is_tool_allowed(self, tool_name: str) -> bool:
        """Return False if tool_name is globally killed."""
        return tool_name not in self._state.disabled_tools


__all__ = ["KillSwitch", "KillSwitchState"]
