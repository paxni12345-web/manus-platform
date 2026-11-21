"""Argument schema and ToolSpec metadata for the chart_create tool.

Callers: packages/tools/chart_create/tool.py and tool registry.
Constraints: Validates ChartSpec and output format (png, svg, html).
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec
from packages.docgen.charts.chart_spec import ChartSpec

TOOL_NAME: Final[str] = "chart_create"
TOOL_DESCRIPTION: Final[str] = (
    "Render a declarative ChartSpec into a themed PNG, SVG, or HTML chart.\n"
    "Use when visualizing metrics, trends, comparisons, or distributions.\n"
    "Do not use for raw tabular spreadsheets; use xlsx_create instead.\n"
    "Caveat: Series value lengths must match the labels length."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 60


class ChartCreateArgs(BaseModel):
    """Validated arguments for the chart_create tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path for the output chart.",
    )
    spec: ChartSpec = Field(description="Declarative ChartSpec definition.")
    format: Literal["png", "svg", "html"] = Field(
        default="png",
        description="Output format: png, svg, or html.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for chart_create."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ChartCreateArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "ChartCreateArgs"]
