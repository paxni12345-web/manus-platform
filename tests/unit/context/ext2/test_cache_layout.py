"""Tests for CacheLayoutPlanner."""

from __future__ import annotations

from packages.context.ext2.cache_layout import CacheLayoutPlanner, PromptSections
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.tool import ToolSpec


def test_changing_time_or_memory_does_not_break_prefix_hash() -> None:
    """Prefix hash stays identical when volatile timestamp or memory changes."""
    planner = CacheLayoutPlanner()
    tools = [
        ToolSpec(
            name="read_file",
            description="Read a file",
            json_schema={"type": "object", "properties": {"path": {"type": "string"}}},
        )
    ]
    out1 = planner.build(
        PromptSections(
            system_prompt="You are a careful coding agent.",
            tools=tools,
            pinned_constraints=["Never edit outside workspace"],
            volatile_timestamp="2026-11-22T10:00:00Z",
            working_memory_text="step 1 working note",
            recent_history=[
                LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])
            ],
        )
    )
    out2 = planner.build(
        PromptSections(
            system_prompt="You are a careful coding agent.",
            tools=tools,
            pinned_constraints=["Never edit outside workspace"],
            volatile_timestamp="2026-11-22T10:05:00Z",
            working_memory_text="step 5 updated working note",
            recent_history=[
                LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")]),
                LLMMessage(role=LLMRole.assistant, content=[TextBlock(text="world")]),
            ],
        )
    )
    assert out1.prefix_hash == out2.prefix_hash
    assert out1.prefix_text == out2.prefix_text
