"""Argument schema and ToolSpec metadata for the notify_user tool.

Callers: packages/tools/notify_user/tool.py, tool registry, and schema utilities.
Constraints: Validates non-empty message and workspace-relative attachment paths.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "notify_user"
TOOL_DESCRIPTION: Final[str] = (
    "Send a non-blocking progress notification to the user with optional "
    "workspace-relative file attachments."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 15
TOOL_READ_ONLY: Final[bool] = False


class NotifyUserArgs(BaseModel):
    """Validated arguments for sending a non-blocking progress message."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(
        min_length=1,
        description="Progress message text to deliver to the user.",
    )
    attachments: list[str] = Field(
        default_factory=list,
        max_length=10,
        description="Optional workspace-relative paths to attach to the message.",
    )

    @field_validator("message")
    @classmethod
    def _validate_message(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("message must be non-empty and free of null bytes")
        return value

    @field_validator("attachments")
    @classmethod
    def _validate_attachments(cls, value: list[str]) -> list[str]:
        return [validate_workspace_relative_path(path) for path in value]


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for notify_user."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=NotifyUserArgs.model_json_schema(),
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
    "NotifyUserArgs",
    "build_tool_spec",
]
