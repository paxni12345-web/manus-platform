"""Base contracts and interfaces for context compaction strategies."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field


def estimate_tokens(text: str) -> int:
    """Estimate token count using ~4 chars per token heuristic."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


class ContextItem(BaseModel):
    """Single unit of context eligible for retention, eviction, or compaction."""

    item_id: str = Field(min_length=1)
    role: str = Field(default="user", min_length=1)
    content: str
    tokens: int = Field(default=0, ge=0)
    step: int = Field(default=0, ge=0)
    kind: str = Field(default="message", min_length=1)
    pinned: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)

    def effective_tokens(self) -> int:
        """Return explicit token count or estimate from content."""
        return self.tokens if self.tokens > 0 else estimate_tokens(self.content)


class ContextState(BaseModel):
    """Snapshot of active context items, goal, pinned facts, and pending todos."""

    items: list[ContextItem] = Field(default_factory=list)
    goal: str = ""
    pinned_facts: list[str] = Field(default_factory=list)
    todos: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def total_tokens(self) -> int:
        """Compute total estimated tokens across all items and pinned/todo text."""
        items_tokens = sum(item.effective_tokens() for item in self.items)
        goal_tokens = estimate_tokens(self.goal)
        facts_tokens = sum(estimate_tokens(f) for f in self.pinned_facts)
        todos_tokens = sum(estimate_tokens(t) for t in self.todos)
        return items_tokens + goal_tokens + facts_tokens + todos_tokens


class StrategyAction(BaseModel):
    """Single planned transformation on one or more context items."""

    action_type: str = Field(min_length=1)
    target_ids: list[str] = Field(default_factory=list)
    replacement_text: str = ""
    saved_tokens: int = Field(default=0, ge=0)
    pointer: str | None = None


class CompactionPlan(BaseModel):
    """Deterministic compaction plan produced by a CompactionStrategy."""

    strategy_name: str = Field(min_length=1)
    actions: list[StrategyAction] = Field(default_factory=list)
    resulting_items: list[ContextItem] = Field(default_factory=list)
    estimated_tokens_before: int = Field(ge=0)
    estimated_tokens_after: int = Field(ge=0)
    preserved_facts: list[str] = Field(default_factory=list)
    notes: str = ""


@runtime_checkable
class CompactionStrategy(Protocol):
    """Protocol implemented by all context compaction strategies."""

    name: str

    def plan(self, state: ContextState, budget: int) -> CompactionPlan:
        """Produce a compaction plan targeting the given token budget."""
        ...


def apply_plan(state: ContextState, plan: CompactionPlan) -> ContextState:
    """Return a new ContextState with the plan's resulting items applied."""
    merged_facts = list(dict.fromkeys([*state.pinned_facts, *plan.preserved_facts]))
    return ContextState(
        items=list(plan.resulting_items),
        goal=state.goal,
        pinned_facts=merged_facts,
        todos=list(state.todos),
        metadata=dict(state.metadata),
    )


def overhead_tokens(state: ContextState) -> int:
    """Return token cost of goal, pinned_facts, and todos outside items."""
    return (
        estimate_tokens(state.goal)
        + sum(estimate_tokens(f) for f in state.pinned_facts)
        + sum(estimate_tokens(t) for t in state.todos)
    )
