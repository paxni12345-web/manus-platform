"""Environment-specific GUI action space and LLM tool-use schema generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.contracts.gui import GuiEnvKind
from packages.gui_agent.types import Action, ActionKind

_DESKTOP_ACTIONS: frozenset[ActionKind] = frozenset(ActionKind)
_ANDROID_ACTIONS: frozenset[ActionKind] = frozenset(
    {
        ActionKind.click,
        ActionKind.double_click,
        ActionKind.type,
        ActionKind.key,
        ActionKind.scroll,
        ActionKind.drag,
        ActionKind.wait,
        ActionKind.open_app,
        ActionKind.screenshot,
        ActionKind.done,
    }
)

_ENV_ACTIONS: dict[GuiEnvKind, frozenset[ActionKind]] = {
    GuiEnvKind.linux_desktop: _DESKTOP_ACTIONS,
    GuiEnvKind.windows_vm: _DESKTOP_ACTIONS,
    GuiEnvKind.android: _ANDROID_ACTIONS,
}


@dataclass(frozen=True, slots=True)
class ActionSpace:
    """Allowed action set and tool-use JSON schema for a target GUI environment."""

    env_kind: GuiEnvKind

    @property
    def allowed_kinds(self) -> frozenset[ActionKind]:
        """Return the set of `ActionKind` values permitted in this environment."""
        return _ENV_ACTIONS[self.env_kind]

    def is_allowed(self, kind: ActionKind) -> bool:
        """Return True when `kind` is permitted in this environment."""
        return kind in self.allowed_kinds

    def validate_action(self, action: Action) -> None:
        """Raise ValueError if `action.kind` is disallowed in this environment."""
        if not self.is_allowed(action.kind):
            raise ValueError(
                f"Action kind {action.kind.value!r} is not allowed in "
                f"environment {self.env_kind.value!r}"
            )

    def to_tool_schema(self) -> dict[str, Any]:
        """Return an LLM tool-use JSON schema restricted to allowed actions."""
        enum_values = sorted(k.value for k in self.allowed_kinds)
        return {
            "name": "gui_action",
            "description": (
                f"Execute a GUI action in the {self.env_kind.value} environment."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": enum_values},
                    "x": {"type": "integer", "minimum": 0, "maximum": 7680},
                    "y": {"type": "integer", "minimum": 0, "maximum": 4320},
                    "to_x": {"type": "integer", "minimum": 0, "maximum": 7680},
                    "to_y": {"type": "integer", "minimum": 0, "maximum": 4320},
                    "text": {"type": "string", "maxLength": 4096},
                    "keys": {"type": "array", "items": {"type": "string"}},
                    "target_ref": {"type": "string", "maxLength": 128},
                    "direction": {
                        "type": "string",
                        "enum": ["up", "down", "left", "right"],
                    },
                    "amount": {"type": "integer", "minimum": 0, "maximum": 10000},
                },
                "required": ["kind"],
                "additionalProperties": False,
            },
        }


__all__ = ["ActionSpace"]
