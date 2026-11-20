"""Argument schema and ToolSpec metadata for the web_fetch tool.

Callers: packages/tools/web_fetch/tool.py, tool registry, and schema utilities.
Constraints: Read-only (read_only=True, risk=low); validates http(s) URL syntax.
"""

from __future__ import annotations

from typing import Final
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "web_fetch"
TOOL_DESCRIPTION: Final[str] = (
    "Fetch a public HTTP/HTTPS web page and extract clean readable markdown. "
    "Set render_js=True only when client-side JavaScript rendering is required."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 45
TOOL_READ_ONLY: Final[bool] = True


class WebFetchArgs(BaseModel):
    """Validated arguments for fetching and extracting content from a public URL."""

    model_config = ConfigDict(extra="forbid")

    url: str = Field(
        min_length=1,
        max_length=2048,
        description="Public HTTP or HTTPS URL to fetch.",
    )
    max_chars: int = Field(
        default=20_000,
        ge=500,
        le=200_000,
        description="Maximum character length of extracted markdown output.",
    )
    render_js: bool = Field(
        default=False,
        description="Use headless browser rendering for JavaScript-heavy pages.",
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
    """Build the canonical ToolSpec for web_fetch."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=WebFetchArgs.model_json_schema(),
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
    "WebFetchArgs",
    "build_tool_spec",
]
