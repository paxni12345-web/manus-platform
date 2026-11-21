"""Argument schema and ToolSpec for the memory_save tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.memory import MemoryKind, MemoryScope
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "memory_save"
TOOL_DESCRIPTION: Final[str] = (
    "Save an explicit user-stated fact or preference to long-term memory. "
    "Sensitive secrets, passwords, and payment cards are strictly blocked."
)


class MemorySaveArgs(BaseModel):
    """Validated arguments for memory_save."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=2000)
    scope: MemoryScope = MemoryScope.user
    kind: MemoryKind = MemoryKind.fact


TOOL_SPEC: Final[ToolSpec] = ToolSpec(
    name=TOOL_NAME,
    description=TOOL_DESCRIPTION,
    json_schema=MemorySaveArgs.model_json_schema(),
    risk=RiskLevel.low,
    timeout_s=15,
    read_only=False,
)

__all__ = ["TOOL_NAME", "TOOL_SPEC", "MemorySaveArgs"]
