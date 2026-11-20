"""Unit tests for packages/sandbox/toolserver/services/screenshot_stream.py."""

from __future__ import annotations

import asyncio
import io
import sys
from types import SimpleNamespace
from typing import Any

import pytest

from packages.sandbox.toolserver.services.screenshot_stream import (
    ScreenshotConfig,
    ScreenshotStream,
)


class _FakeScreenshotPage:
    def __init__(self, frames: list[bytes]) -> None:
        self._frames = list(frames)
        self.calls = 0

    async def screenshot(self, **kwargs: Any) -> bytes:
        assert kwargs["type"] == "jpeg"
        idx = min(self.calls, len(self._frames) - 1)
        self.calls += 1
        return self._frames[idx]


def test_screenshot_rate_limit_and_dedupe(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rapid captures respect `min_interval_ms`; identical frames are deduplicated."""
    clock = [10.0]
    monkeypatch.setattr(
        "packages.sandbox.toolserver.services.screenshot_stream.time.monotonic",
        lambda: clock[0],
    )
    stream = ScreenshotStream(ScreenshotConfig(quality=80, min_interval_ms=250))
    page = _FakeScreenshotPage([b"frame-1", b"frame-1", b"frame-1", b"frame-2"])

    async def _run() -> None:
        f1 = await stream.capture(page, force=False)
        assert f1 is not None and f1.seq == 1 and f1.data_bytes == b"frame-1"

        clock[0] = 10.05  # 50ms < 250ms rate limit
        assert await stream.capture(page, force=False) is None

        clock[0] = 10.40  # >= 250ms, identical bytes deduped
        assert await stream.capture(page, force=False) is None

        # Forced capture emits identical bytes; new bytes advance seq
        forced = await stream.capture(page, force=True)
        assert forced is not None and forced.seq == 2
        assert forced.data_bytes == b"frame-1"
        clock[0] = 11.00
        f3 = await stream.capture(page, force=False)
        assert f3 is not None and f3.seq == 3
        assert f3.data_bytes == b"frame-2"

    asyncio.run(_run())

    with pytest.raises(ValueError):
        ScreenshotStream(ScreenshotConfig(quality=0))


def test_screenshot_downscales_with_pillow_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Oversized image dimensions resize smoothly to max_width via PIL."""

    class _FakeImg:
        def __init__(self, size: tuple[int, int] = (2560, 1600)) -> None:
            self.size = size
            self.mode = "RGBA"

        def __enter__(self) -> _FakeImg:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def resize(self, new_size: tuple[int, int]) -> _FakeImg:
            return _FakeImg(new_size)

        def convert(self, mode: str) -> _FakeImg:
            self.mode = mode
            return self

        def save(self, buf: io.BytesIO, **kwargs: Any) -> None:
            assert kwargs["format"] == "JPEG"
            buf.write(b"resized-jpeg-bytes")

    fake_pil = SimpleNamespace(open=lambda _bio: _FakeImg())
    monkeypatch.setitem(sys.modules, "PIL.Image", fake_pil)

    stream = ScreenshotStream(ScreenshotConfig(max_width=1280, quality=70))
    page = _FakeScreenshotPage([b"raw-large-image"])
    frame = asyncio.run(stream.capture(page, force=True))
    assert frame is not None
    assert frame.width == 1280 and frame.height == 800
    assert frame.data_bytes == b"resized-jpeg-bytes"
