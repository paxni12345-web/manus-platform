"""Unit tests for packages/llm/base.py."""

from __future__ import annotations

import pytest
from pydantic import SecretStr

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
from packages.llm.base import (
    LLMProvider,
    ProviderCapabilities,
    StreamEvent,
    StreamEventType,
    estimate_request_tokens,
    estimate_text_tokens,
    unwrap_secret,
)
from packages.llm.providers.mock import MockProvider


@pytest.mark.unit
def test_unwrap_secret_handles_secretstr_string_and_none() -> None:
    """Extracts trimmed plaintext from SecretStr or raw strings."""
    assert unwrap_secret(None) is None
    assert unwrap_secret("   ") is None
    assert unwrap_secret("  sk-test-123  ") == "sk-test-123"
    assert unwrap_secret(SecretStr("  secret-val ")) == "secret-val"
    assert unwrap_secret(SecretStr("  ")) is None


@pytest.mark.unit
def test_estimate_text_and_request_tokens() -> None:
    """Deterministic 4-char heuristic covers empty text, messages, tools, images."""
    assert estimate_text_tokens("") == 0
    assert estimate_text_tokens("a") == 1
    assert estimate_text_tokens("abcd" * 5) == 5

    empty_req = LLMRequest(model="claude-sonnet-4-6", messages=[])
    assert estimate_request_tokens(empty_req) == 0

    req = LLMRequest(
        model="claude-sonnet-4-6",
        system="Be helpful.",
        messages=[
            LLMMessage(
                role=LLMRole.user,
                content=[
                    TextBlock(text="Analyze file"),
                    ImageBlock(media_type="image/png", data_or_ref="b64data"),
                ],
            ),
            LLMMessage(
                role=LLMRole.assistant,
                content=[ToolUseBlock(id="t1", name="read", input={"path": "a.py"})],
            ),
            LLMMessage(
                role=LLMRole.tool,
                content=[ToolResultBlock(tool_use_id="t1", content=[{"ok": True}])],
            ),
        ],
        tools=[
            ToolSpec(
                name="read",
                description="Read file",
                json_schema={"type": "object", "properties": {}},
            )
        ],
    )
    assert estimate_request_tokens(req) > estimate_text_tokens(req.system)


@pytest.mark.unit
def test_provider_protocol_and_stream_event_contracts() -> None:
    """MockProvider conforms to LLMProvider runtime protocol and frozen models."""
    provider = MockProvider()
    assert isinstance(provider, LLMProvider)

    caps = ProviderCapabilities()
    assert caps.max_context_tokens == 200_000

    ev = StreamEvent(type=StreamEventType.text_delta, text="hi", index=0)
    assert ev.text == "hi"
