"""Unit tests for packages/context/prompt_layout.py."""

from __future__ import annotations

from packages.context.prompt_layout import (
    build_prompt_layout,
    format_plan_section,
    format_prefix_context,
)
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.tool import ToolSpec


def test_prefix_digest_stable_across_turns() -> None:
    """Identical prefix with new trailing history preserves prefix_digest cleanly."""
    tools_a = [
        ToolSpec(name="zeta", description="Z tool", json_schema={"type": "object"}),
        ToolSpec(name="alpha", description="A tool", json_schema={"type": "object"}),
    ]
    tools_b = list(reversed(tools_a))
    plan = Plan(
        items=[TodoItem(id="1", text="Write tests", status=TodoStatus.in_progress)]
    )
    notes = ["Fact A: use pgvector"]

    turn1 = build_prompt_layout(
        model="claude-sonnet-4-5",
        system_prompt="System instruction",
        tools=tools_a,
        plan=plan,
        notes=notes,
        history=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="Turn 1")])],
    )
    turn2 = build_prompt_layout(
        model="claude-sonnet-4-5",
        system_prompt="System instruction",
        tools=tools_b,
        plan=plan,
        notes=notes,
        history=[
            LLMMessage(role=LLMRole.user, content=[TextBlock(text="Turn 1")]),
            LLMMessage(role=LLMRole.assistant, content=[TextBlock(text="Reply 1")]),
            LLMMessage(role=LLMRole.user, content=[TextBlock(text="Turn 2")]),
        ],
    )

    assert [t.name for t in turn1.request.tools] == ["alpha", "zeta"]
    assert [t.name for t in turn2.request.tools] == ["alpha", "zeta"]
    assert turn1.prefix_digest == turn2.prefix_digest
    assert turn1.prefix_message_count == 1
    assert turn2.request.messages[0] == turn1.request.messages[0]
    assert len(turn2.request.messages) == 4


def test_format_plan_and_prefix_helpers() -> None:
    """Plan, notes, and compacted summary render in deterministic fixed order."""
    plan = Plan(items=[TodoItem(id="1", text="Step one", status=TodoStatus.done)])
    plan_text = format_plan_section(plan)
    assert "## Active Plan" in plan_text
    assert "- [done] 1: Step one" in plan_text

    prefix = format_prefix_context(
        plan=plan,
        notes=["Note body"],
        compacted_summary="Previous turns summary",
    )
    plan_idx = prefix.index("## Active Plan")
    notes_idx = prefix.index("## Workspace Notes")
    summary_idx = prefix.index("## Earlier Context Summary")
    assert plan_idx < notes_idx < summary_idx
