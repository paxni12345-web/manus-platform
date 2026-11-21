"""Argument schema and ToolSpec for `request_takeover`."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "request_takeover"
TOOL_DESCRIPTION: Final[str] = (
    "Pause the agent loop and hand browser control to the human user when facing "
    "a CAPTCHA, login form, 2FA prompt, or manual verification gate. NEVER attempt "
    "to solve or bypass CAPTCHAs or enter user passwords yourself. Execution resumes "
    "only after the user releases control or the timeout expires."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.high
TOOL_TIMEOUT_S: Final[int] = 900
TOOL_READ_ONLY: Final[bool] = False


class RequestTakeoverArgs(BaseModel):
    """Arguments for requesting human browser takeover."""

    model_config = ConfigDict(extra="forbid")

    reason: Literal["captcha", "login", "2fa", "manual"]
    message: str = Field(
        min_length=1, max_length=1000, description="Explanation for the user."
    )
    timeout_s: int = Field(
        default=300, ge=10, le=900, description="Max wait time in seconds."
    )


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for request_takeover."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=RequestTakeoverArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
