"""Mapper from provider-native computer-use tool calls to canonical Actions."""

from __future__ import annotations

from typing import Any

from packages.gui_agent.types import Action, ActionKind

_DIRECT_MAP: dict[str, ActionKind] = {
    "click": ActionKind.click,
    "left_click": ActionKind.click,
    "double_click": ActionKind.double_click,
    "right_click": ActionKind.right_click,
    "type": ActionKind.type,
    "key": ActionKind.key,
    "keypress": ActionKind.key,
    "scroll": ActionKind.scroll,
    "drag": ActionKind.drag,
    "left_click_drag": ActionKind.drag,
    "wait": ActionKind.wait,
    "open_app": ActionKind.open_app,
    "screenshot": ActionKind.screenshot,
    "done": ActionKind.done,
}


class NativeComputerUseMapper:
    """Translates provider-specific computer-use schemas into canonical `Action`."""

    def to_action(self, payload: dict[str, Any]) -> Action:
        """Map a provider tool payload to `Action`, rejecting unknown actions."""
        raw_name = str(payload.get("action") or payload.get("type") or "").strip()
        kind = _DIRECT_MAP.get(raw_name.lower())
        if kind is None:
            raise ValueError(f"Unsupported native computer-use action: {raw_name!r}")

        coord = payload.get("coordinate")
        x = payload.get("x")
        y = payload.get("y")
        if isinstance(coord, (list, tuple)) and len(coord) == 2:
            x, y = coord[0], coord[1]

        start_coord = payload.get("start_coordinate")
        end_coord = payload.get("end_coordinate")
        to_x = payload.get("to_x")
        to_y = payload.get("to_y")
        if isinstance(start_coord, (list, tuple)) and len(start_coord) == 2:
            x, y = start_coord[0], start_coord[1]
        if isinstance(end_coord, (list, tuple)) and len(end_coord) == 2:
            to_x, to_y = end_coord[0], end_coord[1]

        raw_keys = payload.get("keys")
        keys: tuple[str, ...] = ()
        if isinstance(raw_keys, (list, tuple)):
            keys = tuple(str(k) for k in raw_keys)
        elif payload.get("key") is not None:
            keys = (str(payload["key"]),)

        return Action(
            kind=kind,
            x=int(x) if x is not None else None,
            y=int(y) if y is not None else None,
            to_x=int(to_x) if to_x is not None else None,
            to_y=int(to_y) if to_y is not None else None,
            text=str(payload["text"]) if payload.get("text") is not None else None,
            keys=keys,
            target_ref=(
                str(payload["target_ref"])
                if payload.get("target_ref") is not None
                else None
            ),
            direction=(
                str(payload["direction"])
                if payload.get("direction") is not None
                else None
            ),
            amount=int(payload.get("amount", 0)),
        )


__all__ = ["NativeComputerUseMapper"]
