"""Sandbox GUI driver for `file_manager`."""

from __future__ import annotations

from dataclasses import dataclass

from packages.gui_agent.types import Action, ActionKind


@dataclass(frozen=True, slots=True)
class FileManagerDriver:
    """Offline/sandboxed GUI workflow driver for `file_manager` (linux)."""

    app_id: str = "file_manager"
    platform: str = "linux"
    requires_approval_on_send: bool = False

    def build_launch_action(self) -> Action:
        """Build allowlisted `open_app` action for `file_manager`."""
        return Action(kind=ActionKind.open_app, target_ref=self.app_id)

    def build_step_actions(
        self, target_ref: str, text: str | None = None
    ) -> list[Action]:
        """Build canonical UI interaction sequence inside sandbox."""
        actions = [Action(kind=ActionKind.click, target_ref=target_ref)]
        if text is not None:
            actions.append(
                Action(kind=ActionKind.type, target_ref=target_ref, text=text)
            )
        return actions


__all__ = ["FileManagerDriver"]
