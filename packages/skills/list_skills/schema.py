"""Input schema for the list_skills tool.

Callers: packages/skills/list_skills/tool.py.
Constraints: Rejects extra fields; risk=low, read_only=True; <= 280 LOC.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel

TOOL_NAME = "list_skills"
TOOL_RISK = RiskLevel.low
TOOL_READ_ONLY = True
TOOL_TIMEOUT_S = 10


class ListSkillsArgs(BaseModel):
    """Arguments for listing or filtering available progressive-disclosure skills."""

    model_config = ConfigDict(extra="forbid")

    query: str | None = Field(
        default=None,
        max_length=200,
        description="Optional keyword query to rank matching skills.",
    )


__all__ = [
    "ListSkillsArgs",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_TIMEOUT_S",
]
