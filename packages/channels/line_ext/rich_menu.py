"""LINE Rich Menu specification, versioning, and per-user/group binding."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RichMenuArea:
    """Clickable tap area inside a LINE Rich Menu."""

    x: int
    y: int
    width: int
    height: int
    action_type: str
    data: str
    label: str = ""

    def to_line_dict(self) -> dict[str, Any]:
        """Serialize tap area to LINE Rich Menu JSON format."""
        return {
            "bounds": {
                "x": self.x,
                "y": self.y,
                "width": self.width,
                "height": self.height,
            },
            "action": {
                "type": self.action_type,
                "label": self.label[:20],
                "data" if self.action_type == "postback" else "text": self.data,
            },
        }


@dataclass(frozen=True, slots=True)
class RichMenuDefinition:
    """Complete LINE Rich Menu definition with image reference and tap areas."""

    menu_id: str
    name: str
    chat_bar_text: str
    areas: tuple[RichMenuArea, ...]
    image_ref: str = ""
    width: int = 2500
    height: int = 1686

    def to_line_payload(self) -> dict[str, Any]:
        """Serialize definition to LINE Messaging API Rich Menu object."""
        return {
            "size": {"width": self.width, "height": self.height},
            "selected": True,
            "name": self.name[:300],
            "chatBarText": self.chat_bar_text[:14],
            "areas": [a.to_line_dict() for a in self.areas],
        }


class RichMenuManager:
    """In-memory Rich Menu registry and per-user/group menu binder."""

    def __init__(self) -> None:
        self._menus: dict[str, RichMenuDefinition] = {}
        self._user_bindings: dict[str, str] = {}

    def upsert_menu(
        self,
        menu_id: str,
        name: str,
        chat_bar_text: str,
        areas: Sequence[RichMenuArea],
        *,
        image_ref: str = "",
    ) -> RichMenuDefinition:
        """Create or update a Rich Menu definition."""
        menu = RichMenuDefinition(
            menu_id=menu_id,
            name=name,
            chat_bar_text=chat_bar_text,
            areas=tuple(areas),
            image_ref=image_ref,
        )
        self._menus[menu_id] = menu
        return menu

    def bind_user(self, target_id: str, menu_id: str) -> None:
        """Bind a user or group ID to an existing Rich Menu."""
        if menu_id not in self._menus:
            raise KeyError(f"Unknown Rich Menu: {menu_id}")
        self._user_bindings[target_id] = menu_id

    def get_active_menu(self, target_id: str) -> RichMenuDefinition | None:
        """Return the active Rich Menu currently visible to `target_id`."""
        menu_id = self._user_bindings.get(target_id)
        return self._menus.get(menu_id) if menu_id is not None else None


__all__ = ["RichMenuArea", "RichMenuDefinition", "RichMenuManager"]
