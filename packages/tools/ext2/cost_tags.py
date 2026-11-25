"""Cost and metering tags for ext2 tools (CPU, latency, and external API usage).

Callers: billing/metering hooks, catalog_builder, and ext2 tools.
Constraints: Imports only packages.contracts and stdlib; <= 300 LOC.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class CostTier(StrEnum):
    """Billing classification for tool invocations."""

    free = "free"
    compute = "compute"
    external_api = "external_api"
    premium_api = "premium_api"


class CostTag(BaseModel):
    """Metering metadata attached to an ext2 tool."""

    tier: CostTier = CostTier.free
    unit: str = Field(default="call", min_length=1)
    unit_cost_usd: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    cpu_ms: int = Field(default=0, ge=0)
    api_calls: int = Field(default=0, ge=0)
    provider: str | None = None

    @property
    def is_billable(self) -> bool:
        """Return True when the tool incurs non-zero cost or external API usage."""
        return self.tier != CostTier.free or self.unit_cost_usd > Decimal("0")


class CostTagRegistry:
    """Registry mapping ext2 tool names to their metering CostTags."""

    def __init__(self) -> None:
        self._tags: dict[str, CostTag] = {}

    def register(self, tool_name: str, tag: CostTag) -> None:
        """Associate a CostTag with tool_name."""
        self._tags[tool_name] = tag

    def get(self, tool_name: str) -> CostTag:
        """Return CostTag for tool_name, defaulting to free tier."""
        return self._tags.get(tool_name, CostTag())

    def estimate_cost(self, tool_name: str, units: int = 1) -> Decimal:
        """Compute estimated USD cost for a given number of units."""
        if units < 0:
            raise ValueError("units must be non-negative")
        return self.get(tool_name).unit_cost_usd * Decimal(units)

    def billable_tools(self) -> list[str]:
        """Return sorted names of tools with billable cost tags."""
        return sorted(name for name, tag in self._tags.items() if tag.is_billable)


__all__ = ["CostTag", "CostTagRegistry", "CostTier"]
