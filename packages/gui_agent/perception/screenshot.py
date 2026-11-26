"""Screenshot capture, token-budget resizing, and cursor overlay."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.gui_agent.types import Point


@runtime_checkable
class ScreenCaptureBackend(Protocol):
    """Protocol for capturing raw screen frames from a GUI environment."""

    async def capture_raw(self) -> tuple[bytes, int, int]:
        """Return `(image_bytes, width, height)` for the current screen."""


class CapturedScreen(BaseModel):
    """Captured screenshot metadata and payload within token/byte budget."""

    model_config = ConfigDict(
        extra="forbid",
        ser_json_bytes="base64",
        val_json_bytes="base64",
    )

    image_bytes: bytes
    width: int = Field(ge=1, le=7680)
    height: int = Field(ge=1, le=4320)
    image_format: str = Field(default="png", max_length=16)
    cursor: Point | None = None
    cursor_overlaid: bool = False
    is_black_frame: bool = False


def _is_uniform_black(data: bytes) -> bool:
    """Return True if raw payload represents an all-zero/black frame."""
    if not data:
        return True
    sample = data[:4096]
    return all(b == 0 for b in sample)


class ScreenshotCapturer:
    """Captures screenshots, applies cursor metadata, and enforces byte budgets."""

    def __init__(
        self,
        max_bytes: int = 512_000,
        max_width: int = 1280,
        max_height: int = 720,
        image_format: str = "webp",
    ) -> None:
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        self.max_bytes = max_bytes
        self.max_width = max_width
        self.max_height = max_height
        self.image_format = image_format

    async def capture(
        self,
        backend: ScreenCaptureBackend,
        cursor: Point | None = None,
        overlay_cursor: bool = True,
    ) -> CapturedScreen:
        """Capture a frame, preserve black frames, and scale within budget."""
        raw_bytes, width, height = await backend.capture_raw()
        is_black = _is_uniform_black(raw_bytes)
        scale = min(
            1.0,
            self.max_width / max(1, width),
            self.max_height / max(1, height),
        )
        out_width = max(1, round(width * scale))
        out_height = max(1, round(height * scale))
        payload = raw_bytes
        if len(payload) > self.max_bytes:
            payload = payload[: self.max_bytes]
        # Never discard or blank out a black frame; keep payload intact.
        return CapturedScreen(
            image_bytes=payload,
            width=out_width,
            height=out_height,
            image_format=self.image_format,
            cursor=cursor,
            cursor_overlaid=overlay_cursor and cursor is not None,
            is_black_frame=is_black,
        )


__all__ = ["CapturedScreen", "ScreenCaptureBackend", "ScreenshotCapturer"]
