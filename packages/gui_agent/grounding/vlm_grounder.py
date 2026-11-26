"""Vision-language model grounder using the LLM router (role=vision)."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.gui_agent.coordinates import DisplayGeometry
from packages.gui_agent.grounding.base import Target
from packages.gui_agent.types import Observation


@runtime_checkable
class VisionRouterPort(Protocol):
    """Protocol for calling a vision-capable model via the LLM router."""

    async def locate_element(
        self,
        instruction: str,
        image_bytes: bytes,
        width: int,
        height: int,
        role: str = "vision",
    ) -> list[dict[str, Any]]:
        """Return candidate `{x, y, confidence, ref?}` dicts in model coords."""


class VlmGrounder:
    """Grounds UI elements via a vision model and maps coords to screen space."""

    def __init__(
        self,
        router: VisionRouterPort,
        geometry: DisplayGeometry,
    ) -> None:
        self.router = router
        self.geometry = geometry

    async def locate(self, instruction: str, observation: Observation) -> list[Target]:
        """Ask the vision model for coordinates and transform to screen space."""
        raw_hits = await self.router.locate_element(
            instruction=instruction,
            image_bytes=observation.screenshot,
            width=self.geometry.model_width,
            height=self.geometry.model_height,
            role="vision",
        )
        targets: list[Target] = []
        for idx, hit in enumerate(raw_hits):
            sx, sy = self.geometry.model_to_screen(float(hit["x"]), float(hit["y"]))
            conf = max(0.0, min(1.0, float(hit.get("confidence", 0.7))))
            ref = str(hit["ref"]) if hit.get("ref") else f"vlm_{idx}"
            targets.append(
                Target(
                    ref=ref,
                    x=sx,
                    y=sy,
                    confidence=conf,
                    source="vlm",
                )
            )
        targets.sort(key=lambda t: t.confidence, reverse=True)
        return targets


__all__ = ["VisionRouterPort", "VlmGrounder"]
