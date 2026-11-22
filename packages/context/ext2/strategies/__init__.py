"""Context compaction strategies subpackage."""

from __future__ import annotations

from packages.context.ext2.strategies.base import (
    CompactionPlan,
    CompactionStrategy,
    ContextItem,
    ContextState,
    StrategyAction,
    apply_plan,
    estimate_tokens,
)
from packages.context.ext2.strategies.extractive_notes import ExtractiveNotesStrategy
from packages.context.ext2.strategies.hierarchical_summary import (
    HierarchicalSummaryStrategy,
)
from packages.context.ext2.strategies.image_downscale import ImageDownscaleStrategy
from packages.context.ext2.strategies.rolling_summary import RollingSummaryStrategy
from packages.context.ext2.strategies.tool_output_eviction import (
    EvictionStore,
    ToolOutputEvictionStrategy,
)

__all__ = [
    "CompactionPlan",
    "CompactionStrategy",
    "ContextItem",
    "ContextState",
    "EvictionStore",
    "ExtractiveNotesStrategy",
    "HierarchicalSummaryStrategy",
    "ImageDownscaleStrategy",
    "RollingSummaryStrategy",
    "StrategyAction",
    "ToolOutputEvictionStrategy",
    "apply_plan",
    "estimate_tokens",
]
