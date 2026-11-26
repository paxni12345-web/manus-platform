"""Unit tests for `packages.gui_agent.perception.window_manager`."""

from __future__ import annotations

from packages.gui_agent.perception.window_manager import WindowManager
from packages.gui_agent.types import BoundingBox, WindowInfo


class _FakeWindowBackend:
    def __init__(self) -> None:
        self.focused_id: str | None = None
        self.windows = [
            WindowInfo(window_id="w1", title="Terminal", app_name="bash"),
            WindowInfo(window_id="w2", title="LibreOffice Writer", app_name="writer"),
        ]

    async def list_windows(self) -> list[WindowInfo]:
        return list(self.windows)

    async def focus_window(self, window_id: str) -> bool:
        self.focused_id = window_id
        return any(w.window_id == window_id for w in self.windows)

    async def move_resize_window(self, window_id: str, bounds: BoundingBox) -> bool:
        return any(w.window_id == window_id for w in self.windows)


async def test_window_manager_focuses_matching_window() -> None:
    backend = _FakeWindowBackend()
    mgr = WindowManager()
    focused = await mgr.focus_by_title(backend, "Writer")
    assert focused is not None
    assert focused.window_id == "w2"
    assert focused.focused is True
    assert backend.focused_id == "w2"
