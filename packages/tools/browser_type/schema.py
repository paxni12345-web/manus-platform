"""Argument schema and ToolSpec metadata for the browser_type tool.

Callers: packages/tools/browser_type/tool.py, tool registry, and schema utilities.
Constraints: Mutating input action (risk=medium, read_only=False); blocks null bytes.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_type"
TOOL_DESCRIPTION: Final[str] = (
    "Type text into an indexed input element from browser_view, optionally "
    "clearing existing content first and submitting the form."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 45
TOOL_READ_ONLY: Final[bool] = False


class BrowserTypeArgs(BaseModel):
    """Validated arguments for typing into an indexed browser input element."""

    model_config = ConfigDict(extra="forbid")

    index: int = Field(
        ge=0,
        description="Interactive input element index from browser_view.",
    )
    text: str = Field(
        description="Text string to type into the input element.",
    )
    clear: bool = Field(
        default=True,
        description="Clear existing input text before typing.",
    )
    submit: bool = Field(
        default=False,
        description="Press Enter after typing to submit the surrounding form.",
    )

    @field_validator("text")
    @classmethod
    def _validate_text(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("text must not contain null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for browser_type."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserTypeArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = [
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "BrowserTypeArgs",
    "build_tool_spec",
]
