"""Sandbox GUI driver for `line_app_android`."""

from __future__ import annotations

from dataclasses import dataclass

from packages.gui_agent.types import Action, ActionKind


@dataclass(frozen=True, slots=True)
class LineAppAndroidDriver:
    """Offline/sandboxed GUI workflow driver for `line_app_android` (android)."""

    app_id: str = "line_app_android"
    platform: str = "android"
    requires_approval_on_send: bool = True

    def build_launch_action(self) -> Action:
        """Build allowlisted `open_app` action for `line_app_android`."""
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


__all__ = ["LineAppAndroidDriver"]
