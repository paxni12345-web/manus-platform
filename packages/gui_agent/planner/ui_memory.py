"""Session-scoped UI element memory to avoid redundant screen exploration."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class UiElementLocation(BaseModel):
    """Remembered coordinates and optional ref for a UI element within an app."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    app_name: str
    label: str
    x: int
    y: int
    target_ref: str | None = None
    hits: int = 1


class UiMemory:
    """Remembers menu/button coordinates per app within a session to reduce steps."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], UiElementLocation] = {}

    @staticmethod
    def _key(app_name: str, label: str) -> tuple[str, str]:
        return (app_name.strip().lower(), label.strip().lower())

    def remember(
        self,
        app_name: str,
        label: str,
        x: int,
        y: int,
        *,
        target_ref: str | None = None,
    ) -> UiElementLocation:
        """Store or update the coordinates of a UI element."""
        key = self._key(app_name, label)
        existing = self._items.get(key)
        hits = (existing.hits + 1) if existing is not None else 1
        entry = UiElementLocation(
            app_name=app_name,
            label=label,
            x=x,
            y=y,
            target_ref=target_ref,
            hits=hits,
        )
        self._items[key] = entry
        return entry

    def lookup(self, app_name: str, label: str) -> UiElementLocation | None:
        """Look up a previously seen UI element location."""
        return self._items.get(self._key(app_name, label))

    def invalidate_app(self, app_name: str) -> int:
        """Remove all remembered elements for an app (e.g., after layout change)."""
        normalized = app_name.strip().lower()
        keys = [k for k in self._items if k[0] == normalized]
        for k in keys:
            del self._items[k]
        return len(keys)

    def clear(self) -> None:
        """Clear all remembered UI locations."""
        self._items.clear()
