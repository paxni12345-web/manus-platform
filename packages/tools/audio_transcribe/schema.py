"""Argument schema and ToolSpec metadata for the audio_transcribe tool.

Callers: packages/tools/audio_transcribe/tool.py and tool registry.
Constraints: Validates workspace-relative audio path, optional lang, and diarize.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "audio_transcribe"
TOOL_DESCRIPTION: Final[str] = (
    "Transcribe a workspace audio file to timestamped text via server-side STT.\n"
    "Use when converting meetings, voice memos, or podcasts into timestamped text.\n"
    "Do not use for scanned PDFs or images; use ocr_extract instead.\n"
    "Caveat: Large audio files are automatically chunked and merged sequentially."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 180


class AudioTranscribeArgs(BaseModel):
    """Validated arguments for the audio_transcribe tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path to the audio file.",
    )
    lang: str | None = Field(
        default=None,
        description="Optional ISO-639-1 language code (e.g. 'th', 'en').",
    )
    diarize: bool = Field(
        default=False,
        description="Whether to request speaker diarization labels.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for audio_transcribe."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=AudioTranscribeArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=True,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "AudioTranscribeArgs"]
