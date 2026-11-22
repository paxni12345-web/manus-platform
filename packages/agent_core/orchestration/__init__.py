"""Orchestration package: DAG workflow execution, wide-research map-reduce, sharding."""

from __future__ import annotations

from packages.agent_core.orchestration.aggregator import (
    AggregatedReport,
    ResearchFinding,
    aggregate_findings,
)
from packages.agent_core.orchestration.budget_split import (
    BudgetAllocation,
    split_budget,
)
from packages.agent_core.orchestration.executor import (
    GraphExecutionResult,
    GraphExecutor,
    NodeOutcome,
)
from packages.agent_core.orchestration.graph import (
    CycleDetectedError,
    SubtaskNode,
    WorkflowGraph,
)
from packages.agent_core.orchestration.map_reduce import (
    WideResearchResult,
    run_wide_research,
)
from packages.agent_core.orchestration.progress import ThrottledProgressEmitter
from packages.agent_core.orchestration.shard import ResearchShard, shard_items

__all__ = [
    "AggregatedReport",
    "BudgetAllocation",
    "CycleDetectedError",
    "GraphExecutionResult",
    "GraphExecutor",
    "NodeOutcome",
    "ResearchFinding",
    "ResearchShard",
    "SubtaskNode",
    "ThrottledProgressEmitter",
    "WideResearchResult",
    "WorkflowGraph",
    "aggregate_findings",
    "run_wide_research",
    "shard_items",
    "split_budget",
]
