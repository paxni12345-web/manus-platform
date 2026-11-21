"""Argument schema and ToolSpec for the memory_forget tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.memory import MemoryScope
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "memory_forget"
TOOL_DESCRIPTION: Final[str] = (
    "Hard-delete a specific memory item and its indexed vectors by item_id."
)


class MemoryForgetArgs(BaseModel):
    """Validated arguments for memory_forget."""

    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1, max_length=64)
    scope: MemoryScope = MemoryScope.user


TOOL_SPEC: Final[ToolSpec] = ToolSpec(
    name=TOOL_NAME,
    description=TOOL_DESCRIPTION,
    json_schema=MemoryForgetArgs.model_json_schema(),
    risk=RiskLevel.medium,
    timeout_s=15,
    read_only=False,
)

__all__ = ["TOOL_NAME", "TOOL_SPEC", "MemoryForgetArgs"]
