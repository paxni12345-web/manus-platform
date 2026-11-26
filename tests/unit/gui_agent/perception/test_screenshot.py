"""Unit tests for `packages.gui_agent.perception.screenshot`."""

from __future__ import annotations

from packages.gui_agent.perception.screenshot import ScreenshotCapturer
from packages.gui_agent.types import Point


class _FakeScreenBackend:
    def __init__(self, payload: bytes, width: int, height: int) -> None:
        self._payload = payload
        self._width = width
        self._height = height

    async def capture_raw(self) -> tuple[bytes, int, int]:
        return (self._payload, self._width, self._height)


async def test_screenshot_respects_budget_and_preserves_black_frame() -> None:
    capturer = ScreenshotCapturer(max_bytes=128, max_width=1280, max_height=720)
    oversized = b"A" * 512
    screen = await capturer.capture(
        _FakeScreenBackend(oversized, 2560, 1440),
        cursor=Point(x=100, y=200),
    )
    assert len(screen.image_bytes) <= 128
    assert screen.width == 1280
    assert screen.height == 720
    assert screen.cursor_overlaid is True

    black_frame = b"\x00" * 64
    black_screen = await capturer.capture(_FakeScreenBackend(black_frame, 1280, 720))
    assert black_screen.is_black_frame is True
    assert black_screen.image_bytes == black_frame
