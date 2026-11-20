"""Unit tests for packages/llm/message_builder.py."""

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
from packages.llm.message_builder import (
    build_anthropic_messages,
    build_gemini_messages,
    build_openai_messages,
    extract_system_and_messages,
)


def _sample_multiturn_request() -> LLMRequest:
    return LLMRequest(
        model="claude-sonnet-4-6",
        system="Primary system prompt.",
        messages=[
            LLMMessage(
                role=LLMRole.system, content=[TextBlock(text="Extra instruction.")]
            ),
            LLMMessage(
                role=LLMRole.user,
                content=[
                    TextBlock(text="Inspect image"),
                    ImageBlock(
                        media_type="image/png",
                        data_or_ref="data:image/png;base64,AAAA",
                    ),
                ],
            ),
            LLMMessage(
                role=LLMRole.assistant,
                content=[
                    ToolUseBlock(id="call_1", name="search", input={"q": "manus"})
                ],
            ),
            LLMMessage(
                role=LLMRole.tool,
                content=[ToolResultBlock(tool_use_id="call_1", content="result ok")],
            ),
        ],
        cache_breakpoints=[0, 2],
    )


@pytest.mark.unit
def test_extract_system_and_validates_tool_pairing() -> None:
    """Folds inline system messages into system text and rejects orphan tool_result."""
    sys_text, msgs = extract_system_and_messages(_sample_multiturn_request())
    assert sys_text == "Primary system prompt.\n\nExtra instruction."
    assert len(msgs) == 3

    orphan_req = LLMRequest.model_construct(
        model="claude-sonnet-4-6",
        system="",
        messages=[
            LLMMessage(
                role=LLMRole.tool,
                content=[ToolResultBlock(tool_use_id="missing", content="err")],
            )
        ],
        tools=[],
        max_tokens=4096,
        temperature=0.0,
        cache_breakpoints=[],
    )
    with pytest.raises(ValueError, match="Orphan tool_result"):
        extract_system_and_messages(orphan_req)


@pytest.mark.unit
def test_build_anthropic_messages_with_cache_and_coalescing() -> None:
    """Applies ephemeral cache markers and translates image/tool blocks accurately."""
    req = _sample_multiturn_request()
    payload = build_anthropic_messages(req, cache_system=True)

    assert isinstance(payload.system, list)
    assert payload.system[0]["cache_control"] == {"type": "ephemeral"}
    # Consecutive user/tool messages coalesce into single Anthropic user turn? Wait:
    # order is user (idx 1) -> assistant (idx 2) -> user/tool (idx 3)
    assert [m["role"] for m in payload.messages] == ["user", "assistant", "user"]
    assert payload.messages[0]["content"][1]["source"]["type"] == "base64"
    assert payload.messages[0]["content"][1]["cache_control"] == {"type": "ephemeral"}
    assert payload.messages[2]["content"][0]["cache_control"] == {"type": "ephemeral"}


@pytest.mark.unit
def test_build_gemini_and_openai_messages_translations() -> None:
    """Translates system, images, tool_use, and tool_result for Gemini & OpenAI."""
    req = _sample_multiturn_request()

    sys_inst, gem_contents = build_gemini_messages(req)
    assert sys_inst == "Primary system prompt.\n\nExtra instruction."
    assert [c["role"] for c in gem_contents] == ["user", "model", "user"]
    assert gem_contents[0]["parts"][1]["inline_data"]["data"] == "AAAA"
    assert gem_contents[1]["parts"][0]["function_call"]["name"] == "search"
    assert gem_contents[2]["parts"][0]["function_response"]["name"] == "search"

    oai_msgs = build_openai_messages(req)
    assert oai_msgs[0] == {"role": "system", "content": sys_inst}
    assert oai_msgs[1]["role"] == "user"
    assert oai_msgs[1]["content"][1]["image_url"]["url"].startswith(
        "data:image/png;base64,"
    )
    assert oai_msgs[2]["tool_calls"][0]["function"]["name"] == "search"
    assert oai_msgs[3] == {
        "role": "tool",
        "tool_call_id": "call_1",
        "content": "result ok",
    }
