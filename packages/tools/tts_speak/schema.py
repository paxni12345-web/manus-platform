"""Argument schema and ToolSpec metadata for the tts_speak tool.

Callers: packages/tools/tts_speak/tool.py and tool registry.
Constraints: Validates text, optional voice/lang, and workspace-relative path.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "tts_speak"
TOOL_DESCRIPTION: Final[str] = (
    "Synthesize spoken audio from text via server-side TTS and save to disk.\n"
    "Use when generating voiceovers, Thai/English narrations, or audio summaries.\n"
    "Do not use to transcribe existing audio; use audio_transcribe instead.\n"
    "Caveat: Long text is automatically split into sentence chunks and concatenated."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 120


class TtsSpeakArgs(BaseModel):
    """Validated arguments for the tts_speak tool."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=20000, description="Text to speak.")
    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path for the output audio file.",
    )
    voice: str | None = Field(default=None, description="Optional voice identifier.")
    lang: str = Field(default="th", description="Language code (e.g. 'th', 'en').")

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for tts_speak."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=TtsSpeakArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "TtsSpeakArgs"]
