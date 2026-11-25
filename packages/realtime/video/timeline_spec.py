"""Validated JSON video editing timeline specification."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TimelineClip(BaseModel):
    """Single video or audio clip on the editing timeline."""

    model_config = ConfigDict(extra="forbid")

    source_path: str = Field(min_length=1, max_length=512)
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    track: Literal["video", "audio"] = "video"

    @model_validator(mode="after")
    def _validate_range(self) -> TimelineClip:
        if self.end_ms <= self.start_ms:
            raise ValueError(
                f"Clip end_ms ({self.end_ms}) must exceed start_ms ({self.start_ms})"
            )
        return self


class TimelineOverlay(BaseModel):
    """Text overlay placed on the video timeline."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=256)
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)

    @model_validator(mode="after")
    def _validate_range(self) -> TimelineOverlay:
        if self.end_ms <= self.start_ms:
            raise ValueError("Overlay end_ms must be greater than start_ms")
        return self


class TimelineSpec(BaseModel):
    """Validated JSON timeline specification consumed by FfmpegGraphBuilder."""

    model_config = ConfigDict(extra="forbid")

    width: int = Field(default=1920, ge=64, le=7680)
    height: int = Field(default=1080, ge=64, le=4320)
    fps: int = Field(default=30, ge=1, le=120)
    clips: list[TimelineClip] = Field(min_length=1, max_length=200)
    overlays: list[TimelineOverlay] = Field(default_factory=list, max_length=100)
