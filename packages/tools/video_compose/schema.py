"""Argument schema and ToolSpec metadata for the video_compose tool.

Callers: packages/tools/video_compose/tool.py and tool registry.
Constraints: Validates output .mp4 path and VideoSpec clips/audio/subtitles.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "video_compose"
TOOL_DESCRIPTION: Final[str] = (
    "Compose an MP4 video from clips, audio, and SRT subtitles using ffmpeg.\n"
    "Use when assembling slides, voiceovers, or clips into an MP4 deliverable.\n"
    "Do not use for still images or decks; use image_generate or pptx_create.\n"
    "Caveat: Uses -preset veryfast with a strict execution timeout."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 180


class VideoClipSpec(BaseModel):
    """Single clip or image slide in a video composition."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, description="Workspace-relative clip/image path.")
    duration_s: float = Field(
        default=3.0, gt=0.0, le=600.0, description="Duration (s)."
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


class VideoSpec(BaseModel):
    """Declarative video composition specification."""

    model_config = ConfigDict(extra="forbid")

    clips: list[VideoClipSpec] = Field(min_length=1, description="Ordered clips.")
    audio: str | None = Field(default=None, description="Optional audio track path.")
    subtitles: str | None = Field(default=None, description="Optional SRT/ASS path.")

    @field_validator("audio", "subtitles")
    @classmethod
    def _validate_optional_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_workspace_relative_path(value)


class VideoComposeArgs(BaseModel):
    """Validated arguments for the video_compose tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path for the output MP4.",
    )
    spec: VideoSpec = Field(description="Video composition specification.")

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for video_compose."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=VideoComposeArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = [
    "TOOL_NAME",
    "TOOL_RISK",
    "TOOL_SPEC",
    "VideoClipSpec",
    "VideoComposeArgs",
    "VideoSpec",
]
