"""Unit tests for packages/llm/providers/mock.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMRole,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)
from packages.llm.errors import LLMRateLimitedError
from packages.llm.providers.mock import (
    MockMatcher,
    MockProvider,
    MockScriptExhaustedError,
)
from packages.llm.streaming import collect_stream


def _req(prompt: str = "hello") -> LLMRequest:
    return LLMRequest(
        model="claude-sonnet-4-6",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=prompt)])],
    )


@pytest.mark.unit
async def test_mock_provider_sequential_matchers_and_exhaustion() -> None:
    """Evaluates matchers before queued responses, resets, and raises on exhaustion."""
    matcher = MockMatcher(
        predicate=lambda r: "ping" in str(r.messages[0].content[0]),
        response="pong",
        max_uses=1,
    )
    provider = MockProvider(
        ["first", LLMRateLimitedError("429")],
        matchers=[matcher],
    )

    r_match = await provider.chat(_req("please ping"))
    assert r_match.content == [TextBlock(text="pong")]

    r_seq = await provider.chat(_req("second"))
    assert r_seq.content == [TextBlock(text="first")]

    with pytest.raises(LLMRateLimitedError):
        await provider.chat(_req("triggers error"))

    with pytest.raises(MockScriptExhaustedError):
        await provider.chat(_req("exhausted"))

    assert provider.remaining == 0
    assert len(provider.calls) == 4

    provider.reset()
    assert provider.remaining == 2
    assert len(provider.calls) == 0


@pytest.mark.unit
async def test_mock_provider_from_yaml_and_streaming(tmp_path: Path) -> None:
    """Loads YAML fixture and streams tool calls and text deterministically."""
    yaml_path = tmp_path / "script.yaml"
    yaml_path.write_text(
        """
model: claude-sonnet-4-6
responses:
  - "hello world"
  - stop_reason: tool_use
    usage:
      tokens_in: 12
      tokens_out: 8
    content:
      - type: tool_use
        id: tu_1
        name: read_file
        input:
          path: readme.md
""",
        encoding="utf-8",
    )

    provider = MockProvider.from_yaml(yaml_path, chunk_size=4)
    first = await collect_stream(provider.stream(_req("1")))
    assert first.content == [TextBlock(text="hello world")]

    second = await collect_stream(provider.stream(_req("2")))
    assert second.stop_reason == StopReason.tool_use
    assert second.usage == Usage(tokens_in=12, tokens_out=8)
    assert second.content == [
        ToolUseBlock(id="tu_1", name="read_file", input={"path": "readme.md"})
    ]
    assert await provider.count_tokens(_req("token check")) > 0
