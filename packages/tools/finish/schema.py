"""Argument schema and ToolSpec metadata for the finish tool.

Callers: packages/tools/finish/tool.py, tool registry, and schema utilities.
Constraints: Reuses DeliverableSpec path validation; validates summary/assumptions.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import DeliverableSpec, RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "finish"
TOOL_DESCRIPTION: Final[str] = (
    "Verify all declared deliverable files exist in the workspace, validate plan "
    "completion, and finalize the task with a user-facing summary."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 60
TOOL_READ_ONLY: Final[bool] = False


class FinishArgs(BaseModel):
    """Validated arguments for verifying deliverables and completing a task."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(
        min_length=1,
        description="Final summary of work completed and verified results.",
    )
    deliverables: list[DeliverableSpec] = Field(
        default_factory=list,
        description="Workspace-relative deliverable files with short descriptions.",
    )
    assumptions: list[str] = Field(
        default_factory=list,
        description="Explicit assumptions, caveats, or deferred todo justifications.",
    )

    @field_validator("summary")
    @classmethod
    def _validate_summary(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("summary must be non-empty and free of null bytes")
        return value

    @field_validator("assumptions")
    @classmethod
    def _validate_assumptions(cls, value: list[str]) -> list[str]:
        for item in value:
            if "\x00" in item or not item.strip():
                raise ValueError("each assumption must be non-empty without null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for finish."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=FinishArgs.model_json_schema(),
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
    "DeliverableSpec",
    "FinishArgs",
    "build_tool_spec",
]
