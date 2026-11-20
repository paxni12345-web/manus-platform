"""Argument schema and ToolSpec metadata for the spawn_subagent tool.

Callers: packages/tools/spawn_subagent/tool.py, registry, and schema utilities.
Constraints: Bounded max_steps [1, 40] (risk=medium, read_only=False).
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "spawn_subagent"
TOOL_DESCRIPTION: Final[str] = (
    "Delegate a bounded subtask to a specialized subagent (e.g., researcher, "
    "coder, or reviewer) and receive its summary and produced artifact paths."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 600
TOOL_READ_ONLY: Final[bool] = False


class SpawnSubagentArgs(BaseModel):
    """Validated arguments for delegating work to a bounded subagent."""

    model_config = ConfigDict(extra="forbid")

    role: str = Field(
        min_length=1,
        max_length=64,
        description="Subagent role name (e.g., 'researcher', 'coder', 'reviewer').",
    )
    instruction: str = Field(
        min_length=1,
        description="Self-contained task prompt and completion criteria.",
    )
    tools: list[str] | None = Field(
        default=None,
        max_length=26,
        description="Optional allowlist of tool names granted to the subagent.",
    )
    max_steps: int | None = Field(
        default=None,
        ge=1,
        le=40,
        description="Optional step cap for the subagent execution (1 to 40).",
    )

    @field_validator("role", "instruction")
    @classmethod
    def _validate_non_empty_text(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("field must be non-empty and free of null bytes")
        return value

    @field_validator("tools")
    @classmethod
    def _validate_tools(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        for tool_name in value:
            if "\x00" in tool_name or not tool_name.strip():
                raise ValueError(f"Invalid tool name in tools allowlist: {tool_name!r}")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for spawn_subagent."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=SpawnSubagentArgs.model_json_schema(),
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
    "SpawnSubagentArgs",
    "build_tool_spec",
]
