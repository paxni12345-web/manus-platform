"""Coordinate transforms between model image space and physical screen space."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DisplayGeometry:
    """Geometry describing model-input image vs. physical monitor layout."""

    screen_width: int
    screen_height: int
    model_width: int
    model_height: int
    dpr: float = 1.0
    monitor_offset_x: int = 0
    monitor_offset_y: int = 0
    letterbox: bool = True

    def __post_init__(self) -> None:
        if self.screen_width <= 0 or self.screen_height <= 0:
            raise ValueError("screen dimensions must be positive")
        if self.model_width <= 0 or self.model_height <= 0:
            raise ValueError("model dimensions must be positive")
        if self.dpr <= 0:
            raise ValueError("dpr must be positive")

    @property
    def _scale_and_pad(self) -> tuple[float, float, float, float]:
        """Return (scale_x, scale_y, pad_x, pad_y) from screen logical to model."""
        if not self.letterbox:
            sx = self.model_width / self.screen_width
            sy = self.model_height / self.screen_height
            return (sx, sy, 0.0, 0.0)
        scale = min(
            self.model_width / self.screen_width,
            self.model_height / self.screen_height,
        )
        pad_x = (self.model_width - self.screen_width * scale) / 2.0
        pad_y = (self.model_height - self.screen_height * scale) / 2.0
        return (scale, scale, pad_x, pad_y)

    def model_to_screen(self, x: float, y: float) -> tuple[int, int]:
        """Map model image coordinates `(x, y)` to physical screen coordinates."""
        sx, sy, pad_x, pad_y = self._scale_and_pad
        logical_x = (x - pad_x) / sx
        logical_y = (y - pad_y) / sy
        clamped_x = max(0.0, min(float(self.screen_width - 1), logical_x))
        clamped_y = max(0.0, min(float(self.screen_height - 1), logical_y))
        phys_x = round(clamped_x * self.dpr) + self.monitor_offset_x
        phys_y = round(clamped_y * self.dpr) + self.monitor_offset_y
        return (phys_x, phys_y)

    def screen_to_model(self, x: float, y: float) -> tuple[int, int]:
        """Map physical screen coordinates `(x, y)` to model image coordinates."""
        sx, sy, pad_x, pad_y = self._scale_and_pad
        logical_x = (x - self.monitor_offset_x) / self.dpr
        logical_y = (y - self.monitor_offset_y) / self.dpr
        model_x = round(logical_x * sx + pad_x)
        model_y = round(logical_y * sy + pad_y)
        clamped_x = max(0, min(self.model_width - 1, model_x))
        clamped_y = max(0, min(self.model_height - 1, model_y))
        return (clamped_x, clamped_y)


__all__ = ["DisplayGeometry"]
