"""Argument schema and ToolSpec metadata for the sql_query tool.

Callers: packages/tools/sql_query/tool.py and tool registry.
Constraints: Read-only SELECT/WITH queries over workspace files; capped row output.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "sql_query"
TOOL_DESCRIPTION: Final[str] = (
    "Run a read-only SQL SELECT/WITH query over workspace CSV/XLSX/Parquet files.\n"
    "Use when aggregating, filtering, or joining tabular datasets in the workspace.\n"
    "Do not use for writes or external databases; mutations and ATTACH are blocked.\n"
    "Caveat: Output is capped at max_rows (default 200) to protect context size."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 60


class SqlQueryArgs(BaseModel):
    """Validated arguments for the sql_query tool."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=10000, description="Read-only SQL.")
    files: list[str] = Field(
        default_factory=list,
        description="Workspace-relative dataset paths registered as tables by stem.",
    )
    max_rows: int = Field(
        default=200,
        ge=1,
        le=1000,
        description="Maximum number of result rows to return.",
    )

    @field_validator("files")
    @classmethod
    def _validate_files(cls, values: list[str]) -> list[str]:
        return [validate_workspace_relative_path(v) for v in values]


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for sql_query."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=SqlQueryArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=True,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "SqlQueryArgs"]
