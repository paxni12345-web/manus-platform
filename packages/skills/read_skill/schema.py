"""Input schema for the read_skill tool.

Callers: packages/skills/read_skill/tool.py.
Constraints: Rejects extra fields; risk=low, read_only=True; <= 280 LOC.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel

TOOL_NAME = "read_skill"
TOOL_RISK = RiskLevel.low
TOOL_READ_ONLY = True
TOOL_TIMEOUT_S = 10


class ReadSkillArgs(BaseModel):
    """Arguments for reading a skill's SKILL.md or an internal resource file."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64, description="Kebab-case skill name.")
    file: str | None = Field(
        default=None,
        max_length=200,
        description="Optional relative file path inside the skill directory.",
    )


__all__ = [
    "ReadSkillArgs",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_TIMEOUT_S",
]
