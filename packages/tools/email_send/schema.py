"""Argument schema and ToolSpec metadata for the email_send tool.

Callers: packages/tools/email_send/tool.py and tool registry.
Constraints: High-risk; enforces recipient limit, email validation, and workspace paths.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "email_send"
TOOL_DESCRIPTION: Final[str] = (
    "Send an email with optional attachments via the user's connected account.\n"
    "Use only when the user explicitly asks to send an email to specific recipients.\n"
    "Do not use for internal notifications or drafting; write a draft file instead.\n"
    "Caveat: High-risk action; always requires explicit user approval before sending."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.high
TOOL_TIMEOUT_S: Final[int] = 60
MAX_RECIPIENTS: Final[int] = 20


class EmailSendArgs(BaseModel):
    """Validated arguments for the email_send tool."""

    model_config = ConfigDict(extra="forbid")

    to: list[EmailStr] = Field(
        min_length=1,
        max_length=MAX_RECIPIENTS,
        description="Recipient email addresses (1..20).",
    )
    subject: str = Field(min_length=1, max_length=300, description="Email subject.")
    body: str = Field(min_length=1, max_length=50000, description="Email body text.")
    attachments: list[str] = Field(
        default_factory=list,
        description="Optional workspace-relative attachment paths.",
    )

    @field_validator("attachments")
    @classmethod
    def _validate_attachments(cls, values: list[str]) -> list[str]:
        return [validate_workspace_relative_path(v) for v in values]


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for email_send."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=EmailSendArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["MAX_RECIPIENTS", "TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "EmailSendArgs"]
