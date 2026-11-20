"""Argument schema and ToolSpec metadata for the deploy_site tool.

Callers: packages/tools/deploy_site/tool.py, tool registry, and schema utilities.
Constraints: High-risk external deployment (risk=high); workspace-relative dir.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "deploy_site"
TOOL_DESCRIPTION: Final[str] = (
    "Deploy a static site directory from the workspace (must contain index.html) "
    "to a public hosting provider using server-side credentials. Requires approval."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.high
TOOL_TIMEOUT_S: Final[int] = 180
TOOL_READ_ONLY: Final[bool] = False


class DeploySiteArgs(BaseModel):
    """Validated arguments for deploying a workspace static site directory."""

    model_config = ConfigDict(extra="forbid")

    dir: str = Field(
        min_length=1,
        description=(
            "Workspace-relative directory containing static site assets ('.' for root)."
        ),
    )
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="Optional site slug or deployment name.",
    )
    provider: str | None = Field(
        default=None,
        min_length=1,
        max_length=32,
        description="Optional hosting provider identifier.",
    )

    @field_validator("dir")
    @classmethod
    def _validate_dir(cls, value: str) -> str:
        if value == ".":
            return value
        return validate_workspace_relative_path(value)

    @field_validator("name", "provider")
    @classmethod
    def _validate_optional_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value or not value.strip() or "/" in value or "\\" in value:
            raise ValueError("site name/provider must be non-empty without slashes")
        return value.strip()


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for deploy_site."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=DeploySiteArgs.model_json_schema(),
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
    "DeploySiteArgs",
    "build_tool_spec",
]
