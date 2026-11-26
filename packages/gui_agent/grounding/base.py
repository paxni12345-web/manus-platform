"""Base Grounder protocol and Target model."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.gui_agent.types import BoundingBox, Observation


class Target(BaseModel):
    """Grounded UI target with optional ref, screen coordinates, and confidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ref: str | None = Field(default=None, max_length=128)
    x: int = Field(ge=0, le=7680)
    y: int = Field(ge=0, le=4320)
    bounds: BoundingBox | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source: str = Field(default="a11y", max_length=32)


@runtime_checkable
class Grounder(Protocol):
    """Protocol for locating UI targets from an instruction and observation."""

    async def locate(self, instruction: str, observation: Observation) -> list[Target]:
        """Return candidate `Target` matches ordered by confidence."""


__all__ = ["Grounder", "Target"]
