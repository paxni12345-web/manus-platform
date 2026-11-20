"""Argument schema and ToolSpec metadata for the browser_press_key tool.

Callers: packages/tools/browser_press_key/tool.py, registry, and schema utilities.
Constraints: Validates non-empty key without null bytes and modifier allowlist.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_press_key"
TOOL_DESCRIPTION: Final[str] = (
    "Send a keyboard key press (such as Enter, Tab, Escape, ArrowDown, or "
    "PageDown) with optional modifier keys to the active browser page."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class BrowserPressKeyArgs(BaseModel):
    """Validated arguments for pressing a key in the sandbox browser."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(
        min_length=1,
        max_length=64,
        description="Key name to press (e.g., 'Enter', 'Tab', 'Escape', 'PageDown').",
    )
    modifiers: list[Literal["Control", "Shift", "Alt", "Meta"]] = Field(
        default_factory=list,
        max_length=4,
        description="Optional modifier keys held during the press.",
    )

    @field_validator("key")
    @classmethod
    def _validate_key(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("key must be non-empty and free of null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for browser_press_key."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserPressKeyArgs.model_json_schema(),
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
    "BrowserPressKeyArgs",
    "build_tool_spec",
]
