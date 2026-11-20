"""Periodic and action-triggered JPEG screenshot capture with deduplication.

Captures viewport frames from Playwright, optionally downscales via Pillow,
rate-limits captures, and avoids emitting duplicate unchanged frames.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import importlib
import io
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.sandbox import ResourceLimits


@dataclass(frozen=True, slots=True)
class ScreenshotConfig:
    """Compression, cadence, and timeout configuration for screenshot streaming."""

    quality: int = 75
    min_interval_ms: int = 250
    max_width: int = 1280
    timeout_ms: int = field(
        default_factory=lambda: min(ResourceLimits().cmd_timeout_s, 15) * 1000
    )


@dataclass(frozen=True, slots=True)
class CapturedFrame:
    """Captured JPEG frame payload ready for SSE/WebSocket delivery to the API."""

    seq: int
    ts_unix: float
    media_type: str
    data_bytes: bytes
    data_b64: str
    sha256: str
    width: int | None = None
    height: int | None = None


def _recompress_jpeg(
    raw_bytes: bytes, *, quality: int, max_width: int
) -> tuple[bytes, int | None, int | None]:
    """Optionally resize and re-encode JPEG via Pillow if installed."""
    try:
        pil_image = importlib.import_module("PIL.Image")
    except ImportError:
        return raw_bytes, None, None

    with pil_image.open(io.BytesIO(raw_bytes)) as img:
        width, height = img.size
        if max_width > 0 and width > max_width:
            ratio = max_width / float(width)
            new_size = (max_width, max(1, int(height * ratio)))
            img = img.resize(new_size)
            width, height = img.size
        if img.mode != "RGB":
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue(), int(width), int(height)


class ScreenshotStream:
    """Stateful capturer enforcing capture cadence and unchanged-frame dedupe."""

    def __init__(self, config: ScreenshotConfig | None = None) -> None:
        self._config = config or ScreenshotConfig()
        if not 1 <= self._config.quality <= 100:
            raise ValueError("quality must be between 1 and 100")
        self._seq = 0
        self._last_capture_mono: float = 0.0
        self._last_sha256: str | None = None

    async def capture(self, page: Any, *, force: bool = False) -> CapturedFrame | None:
        """Capture a JPEG frame; skip unchanged or rate-limited captures."""
        now_mono = time.monotonic()
        elapsed_ms = (now_mono - self._last_capture_mono) * 1000.0
        if not force and self._seq > 0 and elapsed_ms < self._config.min_interval_ms:
            return None

        raw_bytes = bytes(
            await page.screenshot(
                type="jpeg",
                quality=self._config.quality,
                full_page=False,
                timeout=self._config.timeout_ms,
            )
        )
        compressed, width, height = _recompress_jpeg(
            raw_bytes,
            quality=self._config.quality,
            max_width=self._config.max_width,
        )
        digest = hashlib.sha256(compressed).hexdigest()
        self._last_capture_mono = now_mono
        if not force and digest == self._last_sha256:
            return None

        self._seq += 1
        self._last_sha256 = digest
        return CapturedFrame(
            seq=self._seq,
            ts_unix=time.time(),
            media_type="image/jpeg",
            data_bytes=compressed,
            data_b64=base64.b64encode(compressed).decode("ascii"),
            sha256=digest,
            width=width,
            height=height,
        )

    async def stream_loop(
        self,
        page_getter: Callable[[], Any],
        on_frame: Callable[[CapturedFrame], Awaitable[None]],
        stop_event: asyncio.Event,
        *,
        interval_s: float = 0.5,
    ) -> None:
        """Periodically capture and forward changed frames until stop_event is set."""
        sleep_s = max(0.05, interval_s)
        while not stop_event.is_set():
            page = page_getter()
            if page is not None:
                frame = await self.capture(page, force=False)
                if frame is not None:
                    await on_frame(frame)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=sleep_s)
            except TimeoutError:
                continue
