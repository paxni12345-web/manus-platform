"""Attention budget: limits tools, files, and items per step by relevance."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AttentionItem(BaseModel):
    """Candidate tool, file, or snippet competing for per-step attention budget."""

    item_id: str = Field(min_length=1)
    kind: str = Field(min_length=1)  # tool | file | context
    relevance: float = Field(ge=0.0, le=1.0)
    pinned: bool = False


class AttentionBudget:
    """Enforces per-step caps on tools, files, and total context items."""

    def __init__(
        self,
        *,
        max_tools: int = 8,
        max_files: int = 5,
        max_items: int = 16,
    ) -> None:
        self.max_tools = max(1, max_tools)
        self.max_files = max(1, max_files)
        self.max_items = max(1, max_items)

    def select(self, candidates: list[AttentionItem]) -> list[AttentionItem]:
        """Rank candidates by (pinned, relevance) and enforce caps."""
        ordered = sorted(
            candidates,
            key=lambda c: (not c.pinned, -c.relevance, c.item_id),
        )
        selected: list[AttentionItem] = []
        counts: dict[str, int] = {"tool": 0, "file": 0}
        for item in ordered:
            if len(selected) >= self.max_items:
                break
            if item.kind == "tool" and counts["tool"] >= self.max_tools:
                continue
            if item.kind == "file" and counts["file"] >= self.max_files:
                continue
            selected.append(item)
            if item.kind in counts:
                counts[item.kind] += 1
        return selected
