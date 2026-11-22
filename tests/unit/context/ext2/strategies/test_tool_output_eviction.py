"""Tests for ToolOutputEvictionStrategy and EvictionStore."""

from __future__ import annotations

from pathlib import Path

from packages.context.ext2.strategies.base import ContextItem, ContextState, apply_plan
from packages.context.ext2.strategies.tool_output_eviction import (
    EvictionStore,
    ToolOutputEvictionStrategy,
)


def test_evicted_tool_output_can_be_read_back_from_pointer(tmp_path: Path) -> None:
    """Large tool output is evicted to pointer and full payload is readable back."""
    store = EvictionStore(root_dir=tmp_path)
    strategy = ToolOutputEvictionStrategy(
        store=store, min_evict_tokens=20, keep_recent=1
    )
    payload = "FULL_LOG_LINE " * 80
    state = ContextState(
        items=[
            ContextItem(
                item_id="tool-old",
                role="tool",
                content=payload,
                step=1,
                kind="tool_output",
            ),
            ContextItem(
                item_id="msg-recent",
                role="assistant",
                content="Latest step summary",
                step=2,
                kind="message",
            ),
        ]
    )
    plan = strategy.plan(state, budget=80)
    assert len(plan.actions) == 1
    pointer = plan.actions[0].pointer
    assert pointer is not None
    assert store.get(pointer) == payload

    new_state = apply_plan(state, plan)
    assert new_state.total_tokens() < state.total_tokens()
    assert new_state.items[0].kind == "tool_evicted"
