"""Argument schema and ToolSpec metadata for the xlsx_create tool.

Callers: packages/tools/xlsx_create/tool.py and tool registry.
Constraints: Validates workspace-relative .xlsx path and WorkbookSpec sheets.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "xlsx_create"
TOOL_DESCRIPTION: Final[str] = (
    "Create an Excel (.xlsx) workbook with sheets, formulas, formatting, and charts.\n"
    "Use when delivering tabular data, financial models, or KPI spreadsheets.\n"
    "Do not use for simple CSV exports; use file_write instead.\n"
    "Caveat: Only allowlisted Excel functions (SUM, AVERAGE, IF, etc.) are permitted."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 90


class WorkbookSpecArgs(BaseModel):
    """Structured specification for building an XLSX workbook."""

    model_config = ConfigDict(extra="allow")

    theme: str = Field(default="clean-light", description="Theme preset name.")
    sheets: list[dict[str, Any]] = Field(
        min_length=1,
        description="Worksheet specs with name, headers, rows, formats, charts.",
    )
    charts: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Optional top-level chart specs.",
    )


class XlsxCreateArgs(BaseModel):
    """Validated arguments for the xlsx_create tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path ending in .xlsx.",
    )
    spec: WorkbookSpecArgs = Field(
        description="Structured XLSX workbook specification."
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        rel = validate_workspace_relative_path(value)
        if not rel.lower().endswith(".xlsx"):
            raise ValueError("path must end with .xlsx")
        return rel


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for xlsx_create."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=XlsxCreateArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "WorkbookSpecArgs", "XlsxCreateArgs"]
