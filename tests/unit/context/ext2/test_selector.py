"""Tests for StrategySelector decision table."""

from __future__ import annotations

from packages.context.ext2.selector import StrategySelector
from packages.context.ext2.strategies.base import ContextItem, ContextState


def test_selector_matches_decision_table() -> None:
    """Selector picks strategy matching dominant context profile."""
    selector = StrategySelector()

    img_state = ContextState(
        items=[
            ContextItem(
                item_id="img",
                role="user",
                content="png",
                tokens=400,
                kind="image",
            ),
            ContextItem(item_id="txt", role="user", content="hi", tokens=20),
        ]
    )
    assert selector.select(img_state, budget=300).strategy_name == "image_downscale"

    tool_state = ContextState(
        items=[
            ContextItem(
                item_id="t1",
                role="tool",
                content="output " * 80,
                kind="tool_output",
            ),
            ContextItem(item_id="m1", role="user", content="ok", tokens=10),
        ]
    )
    assert (
        selector.select(tool_state, budget=100).strategy_name == "tool_output_eviction"
    )

    long_state = ContextState(
        items=[
            ContextItem(item_id=f"s{i}", role="user", content=f"step {i}", step=i)
            for i in range(60)
        ]
    )
    assert (
        selector.select(long_state, budget=200).strategy_name == "hierarchical_summary"
    )

    num_state = ContextState(
        items=[
            ContextItem(
                item_id="n1",
                role="assistant",
                content="10 20 30 40 50 60 70 80 90 100",
            )
        ]
    )
    assert selector.select(num_state, budget=100).strategy_name == "extractive_notes"
