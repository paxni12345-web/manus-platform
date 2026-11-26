"""Allowlisted application launch and close controller."""

from __future__ import annotations

from packages.gui_agent.types import Action, ActionKind


class AppLaunchController:
    """Enforces an application allowlist before emitting launch/close actions."""

    def __init__(self, allowlist: frozenset[str] | set[str]) -> None:
        self.allowlist: frozenset[str] = frozenset(allowlist)

    def is_allowed(self, app_id: str) -> bool:
        """Return True if `app_id` is in the configured allowlist."""
        return app_id in self.allowlist

    def build_launch_action(self, app_id: str) -> Action:
        """Build an `open_app` action or raise ValueError if not allowlisted."""
        if not self.is_allowed(app_id):
            raise ValueError(f"Application {app_id!r} is not in the GUI allowlist")
        return Action(kind=ActionKind.open_app, target_ref=app_id)

    def build_close_action(self, app_id: str) -> Action:
        """Build a close-window shortcut for an allowlisted application."""
        if not self.is_allowed(app_id):
            raise ValueError(f"Application {app_id!r} is not in the GUI allowlist")
        return Action(kind=ActionKind.key, keys=("Alt_L", "F4"), target_ref=app_id)


__all__ = ["AppLaunchController"]
