"""Extended context engineering package (Wave 2 E32)."""

from __future__ import annotations

from packages.context.ext2.attention_budget import AttentionBudget, AttentionItem
from packages.context.ext2.budgeting import BudgetAllocator, RoleBudget
from packages.context.ext2.cache_layout import CacheLayoutPlanner, PromptSections
from packages.context.ext2.cache_probe import CacheProbe, CacheProbeReport
from packages.context.ext2.compaction_audit import (
    AuditResult,
    CompactionAuditor,
    ProbeQuestion,
)
from packages.context.ext2.fact_pinning import FactPinningRegistry, PinnedFact
from packages.context.ext2.handoff import HandoffBuilder, HandoffPacket
from packages.context.ext2.long_task_ledger import LongTaskLedger
from packages.context.ext2.lost_in_middle_guard import (
    LostInMiddleGuard,
    MiddleRiskReport,
)
from packages.context.ext2.metrics import (
    ContextMetricsCollector,
    ContextMetricsSnapshot,
)
from packages.context.ext2.resume_planner import ResumePlan, ResumePlanner, ResumeStep
from packages.context.ext2.retrieval_over_history import HistoryRetriever
from packages.context.ext2.selector import SelectionResult, StrategySelector
from packages.context.ext2.strategies import (
    CompactionPlan,
    CompactionStrategy,
    ContextItem,
    ContextState,
    EvictionStore,
    ExtractiveNotesStrategy,
    HierarchicalSummaryStrategy,
    ImageDownscaleStrategy,
    RollingSummaryStrategy,
    StrategyAction,
    ToolOutputEvictionStrategy,
    apply_plan,
)
from packages.context.ext2.tiers import (
    EpisodicEvent,
    EpisodicLog,
    MemoryEntry,
    ScratchFiles,
    SemanticLink,
    WorkingMemory,
)
from packages.context.ext2.todo_recitation import TodoRecitation
from packages.context.ext2.world_diff import (
    WorldChange,
    WorldDiffReport,
    diff_world_states,
)
from packages.context.ext2.world_state import WorldStateSnapshot

__all__ = [
    "AttentionBudget",
    "AttentionItem",
    "AuditResult",
    "BudgetAllocator",
    "CacheLayoutPlanner",
    "CacheProbe",
    "CacheProbeReport",
    "CompactionAuditor",
    "CompactionPlan",
    "CompactionStrategy",
    "ContextItem",
    "ContextMetricsCollector",
    "ContextMetricsSnapshot",
    "ContextState",
    "EpisodicEvent",
    "EpisodicLog",
    "EvictionStore",
    "ExtractiveNotesStrategy",
    "FactPinningRegistry",
    "HandoffBuilder",
    "HandoffPacket",
    "HierarchicalSummaryStrategy",
    "HistoryRetriever",
    "ImageDownscaleStrategy",
    "LongTaskLedger",
    "LostInMiddleGuard",
    "MemoryEntry",
    "MiddleRiskReport",
    "PinnedFact",
    "ProbeQuestion",
    "PromptSections",
    "ResumePlan",
    "ResumePlanner",
    "ResumeStep",
    "RoleBudget",
    "RollingSummaryStrategy",
    "ScratchFiles",
    "SelectionResult",
    "SemanticLink",
    "StrategyAction",
    "StrategySelector",
    "TodoRecitation",
    "ToolOutputEvictionStrategy",
    "WorkingMemory",
    "WorldChange",
    "WorldDiffReport",
    "WorldStateSnapshot",
    "apply_plan",
    "diff_world_states",
]
