"""Unit tests for PrefixCachePlanner."""

from __future__ import annotations

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.contracts.tool import ToolSpec
from packages.llm.cache.prefix_cache_planner import PrefixCachePlanner


def test_prefix_cache_planner_increases_hit_rate_with_reordered_tools() -> None:
    planner = PrefixCachePlanner()
    t_a = ToolSpec(name="alpha", description="a", json_schema={"type": "object"})
    t_b = ToolSpec(name="beta", description="b", json_schema={"type": "object"})

    msgs = [
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="turn 1")]),
        LLMMessage(role=LLMRole.assistant, content=[TextBlock(text="ans 1")]),
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="turn 2")]),
        LLMMessage(role=LLMRole.assistant, content=[TextBlock(text="ans 2")]),
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="turn 3")]),
    ]

    r1 = LLMRequest(
        model="claude-sonnet-4-6",
        system="You are helpful.",
        messages=msgs,
        tools=[t_b, t_a],
    )
    r2 = LLMRequest(
        model="claude-sonnet-4-6",
        system="You are helpful.",
        messages=msgs,
        tools=[t_a, t_b],
    )

    p1 = planner.prepare(r1, provider="anthropic")
    p2 = planner.prepare(r2, provider="anthropic")
    assert p1.prefix_hit is False
    assert p2.prefix_hit is True
    assert p1.plan.prefix_digest == p2.plan.prefix_digest
    assert [t.name for t in p1.request.tools] == ["alpha", "beta"]
