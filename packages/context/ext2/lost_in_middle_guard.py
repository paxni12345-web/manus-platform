"""Lost-in-the-middle guard: detects and relocates critical middle items."""

from __future__ import annotations

from dataclasses import dataclass

from packages.context.ext2.strategies.base import ContextItem, ContextState


@dataclass(frozen=True, slots=True)
class MiddleRiskReport:
    """Assessment of important items sitting in the middle third of a long context."""

    total_items: int
    middle_indices: list[int]
    at_risk_item_ids: list[str]
    high_risk: bool


class LostInMiddleGuard:
    """Detects critical items in the middle of long contexts and moves them to edges."""

    def __init__(self, *, min_items_for_risk: int = 6) -> None:
        self._min_items = max(3, min_items_for_risk)

    def _is_critical(self, item: ContextItem) -> bool:
        return item.pinned or bool(item.metadata.get("critical", False))

    def assess_risk(self, state: ContextState) -> MiddleRiskReport:
        """Inspect whether any critical items sit in the middle third."""
        n = len(state.items)
        if n < self._min_items:
            return MiddleRiskReport(
                total_items=n,
                middle_indices=[],
                at_risk_item_ids=[],
                high_risk=False,
            )

        start = n // 3
        end = (2 * n) // 3
        middle_indices: list[int] = []
        at_risk: list[str] = []
        for idx in range(start, end):
            item = state.items[idx]
            if self._is_critical(item):
                middle_indices.append(idx)
                at_risk.append(item.item_id)

        return MiddleRiskReport(
            total_items=n,
            middle_indices=middle_indices,
            at_risk_item_ids=at_risk,
            high_risk=bool(at_risk),
        )

    def reposition(self, state: ContextState, *, anchor: str = "head") -> ContextState:
        """Move critical middle items to head or tail so none remain in middle."""
        report = self.assess_risk(state)
        if not report.high_risk:
            return state

        at_risk_set = set(report.at_risk_item_ids)
        moved = [i for i in state.items if i.item_id in at_risk_set]
        remaining = [i for i in state.items if i.item_id not in at_risk_set]

        if anchor == "tail":
            reordered = [*remaining, *moved]
        else:
            reordered = [*moved, *remaining]
        return state.model_copy(update={"items": reordered})
