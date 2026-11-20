"""Argument schema and ToolSpec metadata for the browser_console tool.

Callers: packages/tools/browser_console/tool.py, registry, and schema utilities.
Constraints: Executes page JS (risk=medium, read_only=False); timeout bounded [1, 30].
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_console"
TOOL_DESCRIPTION: Final[str] = (
    "Evaluate a JavaScript expression in the active browser page context and "
    "return JSON-serializable output alongside recent console logs."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class BrowserConsoleArgs(BaseModel):
    """Validated arguments for evaluating JavaScript inside the browser page."""

    model_config = ConfigDict(extra="forbid")

    script: str = Field(
        min_length=1,
        description="JavaScript expression or function body to evaluate.",
    )
    timeout_s: int = Field(
        default=10,
        ge=1,
        le=30,
        description="Evaluation timeout in seconds (1 to 30).",
    )

    @field_validator("script")
    @classmethod
    def _validate_script(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("script must be non-empty and free of null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for browser_console."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserConsoleArgs.model_json_schema(),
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
    "BrowserConsoleArgs",
    "build_tool_spec",
]
