"""Argument schema and ToolSpec for `browser_download_wait`."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_download_wait"
TOOL_DESCRIPTION: Final[str] = (
    "Wait for a browser download to land in `/workspace/downloads`, scan it for "
    "safety, and return its workspace path. Use immediately after clicking a "
    "download link. Dangerous executable extensions are quarantined and rejected, "
    "and missing files raise a timeout error."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 60
TOOL_READ_ONLY: Final[bool] = False


class BrowserDownloadWaitArgs(BaseModel):
    """Arguments for waiting and scanning a browser download."""

    model_config = ConfigDict(extra="forbid")

    timeout_s: int = Field(default=30, ge=1, le=300, description="Max wait seconds.")
    expect: str | None = Field(
        default=None, description="Expected filename or substring."
    )


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for browser_download_wait."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserDownloadWaitArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
