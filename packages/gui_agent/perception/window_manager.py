"""Window listing, focusing, and arrangement helpers."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from packages.gui_agent.types import BoundingBox, WindowInfo


@runtime_checkable
class WindowBackend(Protocol):
    """Protocol for querying and controlling OS windows in the sandbox."""

    async def list_windows(self) -> list[WindowInfo]:
        """Return currently open windows."""

    async def focus_window(self, window_id: str) -> bool:
        """Bring `window_id` to the foreground."""

    async def move_resize_window(self, window_id: str, bounds: BoundingBox) -> bool:
        """Reposition and resize `window_id` to `bounds`."""


class WindowManager:
    """High-level window lookup, focus, and arrangement controller."""

    async def list_windows(self, backend: WindowBackend) -> tuple[WindowInfo, ...]:
        """Return all open windows from `backend`."""
        return tuple(await backend.list_windows())

    async def focus_by_title(
        self, backend: WindowBackend, title_query: str
    ) -> WindowInfo | None:
        """Find the first window whose title matches `title_query` and focus it."""
        query = title_query.strip().lower()
        if not query:
            return None
        windows = await backend.list_windows()
        for win in windows:
            if query in win.title.lower() or query in win.app_name.lower():
                if await backend.focus_window(win.window_id):
                    return WindowInfo(
                        window_id=win.window_id,
                        title=win.title,
                        app_name=win.app_name,
                        focused=True,
                        bounds=win.bounds,
                    )
                return None
        return None

    async def arrange(
        self, backend: WindowBackend, window_id: str, bounds: BoundingBox
    ) -> bool:
        """Move and resize `window_id` to `bounds`."""
        return await backend.move_resize_window(window_id, bounds)


__all__ = ["WindowBackend", "WindowManager"]
