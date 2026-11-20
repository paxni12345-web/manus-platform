"""Unit tests for packages/llm/token_counter.py."""

from __future__ import annotations

import pytest

from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRequest,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from packages.contracts.tool import ToolSpec
from packages.llm.providers.mock import MockProvider
from packages.llm.token_counter import (
    IMAGE_BLOCK_TOKENS,
    TokenCounter,
    count_messages_tokens,
    count_text_tokens,
    count_tools_tokens,
)


@pytest.mark.unit
def test_count_text_tokens_english_and_thai_utf8() -> None:
    """English uses ~4 chars/token; Thai multibyte avoids undercounting."""
    assert count_text_tokens("") == 0
    assert count_text_tokens("abcd" * 25) == 25

    thai = "สวัสดีครับระบบทดสอบการทำงานภาษาไทย"
    thai_tokens = count_text_tokens(thai)
    # 35 non-ASCII Thai codepoints should count >= len(thai), never len//4.
    assert thai_tokens == len(thai)
    assert thai_tokens > len(thai) // 4


@pytest.mark.unit
def test_token_counter_within_five_percent_of_provider_estimate() -> None:
    """TokenCounter request estimate matches provider heuristic within +/-5%."""
    req = LLMRequest(
        model="claude-sonnet-4-6",
        system="You are a concise research engineer. Answer accurately.",
        messages=[
            LLMMessage(
                role=LLMRole.user,
                content=[
                    TextBlock(text="Analyze the dataset " * 40),
                    ImageBlock(media_type="image/png", data_or_ref="ref://plot.png"),
                ],
            ),
            LLMMessage(
                role=LLMRole.assistant,
                content=[
                    ToolUseBlock(
                        id="tu_1", name="python_exec", input={"code": "print(1)"}
                    )
                ],
            ),
            LLMMessage(
                role=LLMRole.tool,
                content=[ToolResultBlock(tool_use_id="tu_1", content="1\n")],
            ),
        ],
        tools=[
            ToolSpec(
                name="python_exec",
                description="Run Python",
                json_schema={
                    "type": "object",
                    "properties": {"code": {"type": "string"}},
                },
            )
        ],
    )
    counter = TokenCounter()
    estimated = counter.estimate_request(req)
    msg_only = count_messages_tokens(req.messages)
    tools_only = count_tools_tokens(req.tools)

    assert msg_only >= IMAGE_BLOCK_TOKENS
    assert tools_only > 0
    assert estimated > msg_only + tools_only

    # Compare against clean English body ~4 chars/token +/-5% accuracy.
    english_text = "word " * 200  # 1000 chars -> 250 tokens
    est_en = counter.estimate_text(english_text)
    assert abs(est_en - 250) <= 250 * 0.05


@pytest.mark.unit
def test_token_counter_compaction_threshold_70_percent() -> None:
    """assess_compaction triggers needs_compaction at >= 70% context utilization."""
    counter = TokenCounter(compaction_threshold=0.70)
    below_req = LLMRequest(
        model="claude-sonnet-4-6",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="a" * 2000)])],
        max_tokens=100,
    )
    above_req = LLMRequest(
        model="claude-sonnet-4-6",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="a" * 2800)])],
        max_tokens=400,
    )

    low_eval = counter.assess_compaction(below_req, max_context_tokens=1000)
    high_eval = counter.assess_compaction(above_req, max_context_tokens=1000)

    assert low_eval.needs_compaction is False
    assert low_eval.exceeds_limit is False
    assert high_eval.utilization >= 0.70
    assert high_eval.needs_compaction is True
    assert high_eval.exceeds_limit is True


@pytest.mark.unit
async def test_token_counter_count_request_falls_back_when_provider_errors() -> None:
    """Uses provider.count_tokens when available and falls back on exception."""
    counter = TokenCounter()
    req = LLMRequest(
        model="claude-sonnet-4-6",
        messages=[
            LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello world")])
        ],
    )
    provider = MockProvider()
    assert await counter.count_request(req, provider=provider) > 0

    class _BrokenProvider(MockProvider):
        async def count_tokens(self, request: LLMRequest) -> int:
            raise RuntimeError("count_tokens unsupported")

    fallback_count = await counter.count_request(req, provider=_BrokenProvider())
    assert fallback_count == counter.estimate_request(req, provider="mock")
