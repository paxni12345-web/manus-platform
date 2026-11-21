"""Argument schema and ToolSpec for `browser_upload_file`."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_upload_file"
TOOL_DESCRIPTION: Final[str] = (
    "Attach a file from `/workspace` to an `<input type=file>` element by index. "
    "Use only for file upload inputs visible in the latest `browser_view` snapshot. "
    "Paths outside `/workspace` are strictly rejected by path_guard, and non-file "
    "input elements return an error."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 45
TOOL_READ_ONLY: Final[bool] = False


class BrowserUploadFileArgs(BaseModel):
    """Arguments for uploading a workspace file into a file input element."""

    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=0, description="Element index of `<input type=file>`.")
    path: str = Field(
        min_length=1, description="Workspace-relative or `/workspace/` file path."
    )


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for browser_upload_file."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserUploadFileArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
