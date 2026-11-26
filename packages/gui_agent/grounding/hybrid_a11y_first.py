"""Hybrid grounding cascade: accessibility tree first, then OCR, then VLM."""

from __future__ import annotations

from packages.gui_agent.grounding.base import Grounder, Target
from packages.gui_agent.types import A11yNode, Observation


def _flatten_a11y(nodes: tuple[A11yNode, ...]) -> list[A11yNode]:
    out: list[A11yNode] = []

    def _walk(items: tuple[A11yNode, ...]) -> None:
        for item in items:
            out.append(item)
            if item.children:
                _walk(item.children)

    _walk(nodes)
    return out


class HybridA11yFirstGrounder:
    """Locates targets using a11y first, falling back to OCR and then VLM."""

    def __init__(self, vlm_grounder: Grounder | None = None) -> None:
        self.vlm_grounder = vlm_grounder

    async def locate(self, instruction: str, observation: Observation) -> list[Target]:
        """Try a11y -> OCR -> VLM, stopping at the first tier with matches."""
        query = instruction.strip().lower()
        if not query:
            return []

        if observation.a11y_tree:
            a11y_hits = self._match_a11y(query, observation.a11y_tree)
            if a11y_hits:
                return a11y_hits

        if observation.ocr_blocks:
            ocr_hits: list[Target] = []
            for idx, block in enumerate(observation.ocr_blocks):
                if query in block.text.lower():
                    cx, cy = block.bounds.center
                    ocr_hits.append(
                        Target(
                            ref=f"ocr_{idx}",
                            x=cx,
                            y=cy,
                            bounds=block.bounds,
                            confidence=block.confidence,
                            source="ocr",
                        )
                    )
            if ocr_hits:
                ocr_hits.sort(key=lambda t: t.confidence, reverse=True)
                return ocr_hits

        if self.vlm_grounder is not None:
            return await self.vlm_grounder.locate(instruction, observation)

        return []

    @staticmethod
    def _match_a11y(query: str, nodes: tuple[A11yNode, ...]) -> list[Target]:
        hits: list[Target] = []
        for node in _flatten_a11y(nodes):
            if not node.enabled or node.bounds is None:
                continue
            name_l = node.name.lower()
            if query == name_l or query in name_l or query == node.ref.lower():
                cx, cy = node.bounds.center
                conf = 0.98 if query == name_l else 0.85
                hits.append(
                    Target(
                        ref=node.ref,
                        x=cx,
                        y=cy,
                        bounds=node.bounds,
                        confidence=conf,
                        source="a11y",
                    )
                )
        hits.sort(key=lambda t: t.confidence, reverse=True)
        return hits


__all__ = ["HybridA11yFirstGrounder"]
