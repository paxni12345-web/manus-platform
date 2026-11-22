"""Decision-table selector for choosing the best compaction strategy."""

from __future__ import annotations

import re
from dataclasses import dataclass

from packages.context.ext2.strategies.base import CompactionStrategy, ContextState
from packages.context.ext2.strategies.extractive_notes import ExtractiveNotesStrategy
from packages.context.ext2.strategies.hierarchical_summary import (
    HierarchicalSummaryStrategy,
)
from packages.context.ext2.strategies.image_downscale import ImageDownscaleStrategy
from packages.context.ext2.strategies.rolling_summary import RollingSummaryStrategy
from packages.context.ext2.strategies.tool_output_eviction import (
    ToolOutputEvictionStrategy,
)

_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


@dataclass(frozen=True, slots=True)
class SelectionProfile:
    """Measured features of a ContextState used by the strategy decision table."""

    total_tokens: int
    item_count: int
    tool_output_ratio: float
    image_ratio: float
    numeric_density: float


@dataclass(frozen=True, slots=True)
class SelectionResult:
    """Chosen strategy and reason from the decision table."""

    strategy_name: str
    strategy: CompactionStrategy
    reason: str
    profile: SelectionProfile


def profile_state(state: ContextState) -> SelectionProfile:
    """Compute size, content-kind ratios, and numeric density for a ContextState."""
    total = max(1, state.total_tokens())
    tool_tokens = sum(
        i.effective_tokens() for i in state.items if i.kind == "tool_output"
    )
    image_tokens = sum(i.effective_tokens() for i in state.items if i.kind == "image")
    total_chars = max(1, sum(len(i.content) for i in state.items))
    num_hits = sum(len(_NUMBER_RE.findall(i.content)) for i in state.items)
    return SelectionProfile(
        total_tokens=state.total_tokens(),
        item_count=len(state.items),
        tool_output_ratio=tool_tokens / total,
        image_ratio=image_tokens / total,
        numeric_density=(num_hits * 100.0) / total_chars,
    )


class StrategySelector:
    """Selects a CompactionStrategy deterministically from a decision table."""

    def select(self, state: ContextState, budget: int) -> SelectionResult:
        """Choose the most appropriate strategy given state profile and budget."""
        prof = profile_state(state)
        if prof.image_ratio >= 0.30:
            strat: CompactionStrategy = ImageDownscaleStrategy()
            return SelectionResult(
                strategy_name=strat.name,
                strategy=strat,
                reason="Image tokens >= 30% of context",
                profile=prof,
            )
        if prof.tool_output_ratio >= 0.35:
            strat = ToolOutputEvictionStrategy()
            return SelectionResult(
                strategy_name=strat.name,
                strategy=strat,
                reason="Tool output tokens >= 35% of context",
                profile=prof,
            )
        if prof.item_count >= 50 or prof.total_tokens > max(1, budget) * 3:
            strat = HierarchicalSummaryStrategy()
            return SelectionResult(
                strategy_name=strat.name,
                strategy=strat,
                reason="Very long task (>=50 items or >3x budget)",
                profile=prof,
            )
        if prof.numeric_density >= 1.5:
            strat = ExtractiveNotesStrategy()
            return SelectionResult(
                strategy_name=strat.name,
                strategy=strat,
                reason="High numeric/fact density requires extractive preservation",
                profile=prof,
            )
        strat = RollingSummaryStrategy()
        return SelectionResult(
            strategy_name=strat.name,
            strategy=strat,
            reason="Default balanced prose/history compaction",
            profile=prof,
        )
