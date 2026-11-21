"""Argument schema and ToolSpec metadata for the data_profile tool.

Callers: packages/tools/data_profile/tool.py and tool registry.
Constraints: Validates workspace-relative csv/xlsx/parquet path and sample_rows.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "data_profile"
TOOL_DESCRIPTION: Final[str] = (
    "Profile a CSV, XLSX, or Parquet dataset schema, types, nulls, and duplicates.\n"
    "Use before writing SQL queries or charts to inspect columns and quality.\n"
    "Do not use for unstructured text or PDFs; use file_read or ocr_extract.\n"
    "Caveat: Returns up to sample_rows preview rows (default 5) for compactness."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 60


class DataProfileArgs(BaseModel):
    """Validated arguments for the data_profile tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path to a .csv, .xlsx, or .parquet file.",
    )
    sample_rows: int = Field(
        default=5,
        ge=0,
        le=50,
        description="Number of sample rows to include in the profile.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for data_profile."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=DataProfileArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=True,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "DataProfileArgs"]
