"""Argument schema and ToolSpec metadata for the browser_navigate tool.

Callers: packages/tools/browser_navigate/tool.py, registry, and schema utilities.
Constraints: Enforces http(s) URL syntax and wait_until ('load' or 'networkidle').
"""

from __future__ import annotations

from typing import Final, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_navigate"
TOOL_DESCRIPTION: Final[str] = (
    "Navigate the sandbox browser to an HTTP/HTTPS URL and return the page "
    "title, final URL, and HTTP status."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 90
TOOL_READ_ONLY: Final[bool] = False


class BrowserNavigateArgs(BaseModel):
    """Validated arguments for navigating the sandbox browser to a URL."""

    model_config = ConfigDict(extra="forbid")

    url: str = Field(
        min_length=1,
        max_length=2048,
        description="HTTP or HTTPS URL to open in the sandbox browser.",
    )
    wait_until: Literal["load", "networkidle"] = Field(
        default="load",
        description="Page readiness condition to wait for ('load' or 'networkidle').",
    )

    @field_validator("url")
    @classmethod
    def _validate_url(cls, value: str) -> str:
        if not value or value != value.strip() or any(ord(c) < 32 for c in value):
            raise ValueError("url must not have control chars or outer whitespace")
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            raise ValueError("url must be a valid http:// or https:// URL")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for browser_navigate."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserNavigateArgs.model_json_schema(),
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
    "BrowserNavigateArgs",
    "build_tool_spec",
]
