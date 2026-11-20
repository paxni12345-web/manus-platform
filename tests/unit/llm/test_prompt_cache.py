"""Unit tests for packages/llm/prompt_cache.py."""

from __future__ import annotations

import pytest

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.contracts.tool import ToolSpec
from packages.llm.base import ProviderCapabilities
from packages.llm.prompt_cache import (
    apply_prompt_cache,
    compute_cache_prefix_digest,
    max_breakpoints_for_provider,
    plan_cache_breakpoints,
)


def _sample_request(
    n_messages: int = 6, existing_bps: list[int] | None = None
) -> LLMRequest:
    msgs = [
        LLMMessage(
            role=LLMRole.user if idx % 2 == 0 else LLMRole.assistant,
            content=[TextBlock(text=f"turn {idx}")],
        )
        for idx in range(n_messages)
    ]
    return LLMRequest(
        model="claude-sonnet-4-6",
        system="Static system prompt.",
        messages=msgs,
        tools=[
            ToolSpec(
                name="shell_exec",
                description="Execute command",
                json_schema={
                    "type": "object",
                    "properties": {"cmd": {"type": "string"}},
                },
            )
        ],
        cache_breakpoints=existing_bps or [],
    )


@pytest.mark.unit
def test_max_breakpoints_respects_provider_caps() -> None:
    """Anthropic allows 4, Gemini 1, OpenAI-compat 0, and capabilities check works."""
    assert max_breakpoints_for_provider("anthropic") == 4
    assert max_breakpoints_for_provider("gemini") == 1
    assert max_breakpoints_for_provider("openai-compat") == 0
    assert max_breakpoints_for_provider("openai_compat") == 0
    assert (
        max_breakpoints_for_provider(ProviderCapabilities(supports_prompt_cache=False))
        == 0
    )
    assert (
        max_breakpoints_for_provider(ProviderCapabilities(supports_prompt_cache=True))
        == 4
    )


@pytest.mark.unit
def test_plan_cache_breakpoints_bounds_within_provider_max() -> None:
    """Total cache breakpoints (system + tools + messages) never exceed provider max."""
    req = _sample_request(n_messages=8, existing_bps=[0, 1, 2, 3, 4])

    # Anthropic cap = 4 -> 1 system + 1 tools + at most 2 message breakpoints
    anth_plan = plan_cache_breakpoints(req, provider="anthropic")
    used_total = (
        int(anth_plan.system_cached)
        + int(anth_plan.tools_cached)
        + len(anth_plan.breakpoints)
    )
    assert used_total <= 4
    assert len(anth_plan.breakpoints) == 2
    assert len(anth_plan.dropped_breakpoints) > 0

    # Gemini cap = 1 -> only system breakpoint fits
    gem_plan = plan_cache_breakpoints(req, provider="gemini")
    assert gem_plan.system_cached is True
    assert gem_plan.tools_cached is False
    assert gem_plan.breakpoints == ()

    # OpenAI-compat cap = 0 -> no explicit breakpoints
    oai_plan = plan_cache_breakpoints(req, provider="openai-compat")
    assert oai_plan.system_cached is False
    assert oai_plan.breakpoints == ()


@pytest.mark.unit
def test_prefix_digest_remains_stable_when_tail_messages_appended() -> None:
    """Appending turns after breakpoint preserves prefix digest."""
    base_req = apply_prompt_cache(_sample_request(n_messages=6), provider="anthropic")
    assert len(base_req.cache_breakpoints) == 1
    last_bp = base_req.cache_breakpoints[-1]

    extended_req = base_req.model_copy(
        update={
            "messages": [
                *base_req.messages,
                LLMMessage(
                    role=LLMRole.user, content=[TextBlock(text="new tail question")]
                ),
            ]
        }
    )
    changed_sys = base_req.model_copy(update={"system": "Modified system prompt."})

    d_base = compute_cache_prefix_digest(base_req, prefix_end_index=last_bp)
    d_ext = compute_cache_prefix_digest(extended_req, prefix_end_index=last_bp)
    d_sys = compute_cache_prefix_digest(changed_sys, prefix_end_index=last_bp)

    assert d_base == d_ext
    assert d_base != d_sys
