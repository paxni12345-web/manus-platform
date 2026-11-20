"""Unit tests for LLM content blocks, messages, requests, and tool pairing.

Target: packages/contracts/llm.py.
Constraints: Every tool_result must strictly pair with a preceding tool_use.id.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    Usage,
    validate_tool_pairs,
)


def test_llm_request_accepts_properly_paired_tool_use_and_tool_result() -> None:
    """Assistant tool_use blocks paired with subsequent user tool_result blocks pass."""
    messages = [
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="Check workspace")]),
        LLMMessage(
            role=LLMRole.assistant,
            content=[
                ToolUseBlock(id="tu_1", name="file_list", input={"path": "."}),
                ToolUseBlock(id="tu_2", name="shell_view", input={"session_id": "s1"}),
            ],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[
                ToolResultBlock(tool_use_id="tu_1", content="README.md"),
                ToolResultBlock(tool_use_id="tu_2", content="ok"),
            ],
        ),
    ]
    req = LLMRequest(model="claude-sonnet-4-6", system="Be concise", messages=messages)
    assert len(req.messages) == 3


def test_llm_rejects_orphan_mismatched_and_dangling_tool_blocks() -> None:
    """Missing, mismatched, duplicate, or dangling tool_use/tool_result raises error."""
    with pytest.raises(ValidationError, match="Orphan tool_result"):
        LLMRequest(
            model="claude-sonnet-4-6",
            messages=[
                LLMMessage(
                    role=LLMRole.user,
                    content=[ToolResultBlock(tool_use_id="missing", content="x")],
                )
            ],
        )

    with pytest.raises(ValidationError, match="invalid tool_use_id"):
        LLMRequest(
            model="claude-sonnet-4-6",
            messages=[
                LLMMessage(
                    role=LLMRole.assistant,
                    content=[ToolUseBlock(id="tu_1", name="file_read", input={})],
                ),
                LLMMessage(
                    role=LLMRole.user,
                    content=[ToolResultBlock(tool_use_id="tu_wrong", content="x")],
                ),
            ],
        )

    with pytest.raises(ValidationError, match="Trailing unpaired tool_use"):
        LLMRequest(
            model="claude-sonnet-4-6",
            messages=[
                LLMMessage(
                    role=LLMRole.assistant,
                    content=[ToolUseBlock(id="tu_1", name="file_read", input={})],
                )
            ],
        )

    # Partial sequence allowed when require_complete=False (e.g., mid-step checkpoint)
    validate_tool_pairs(
        [
            LLMMessage(
                role=LLMRole.assistant,
                content=[ToolUseBlock(id="tu_1", name="file_read", input={})],
            )
        ],
        require_complete=False,
    )


def test_llm_message_role_guards_and_response_round_trip() -> None:
    """Assistant cannot hold tool_result; user cannot hold tool_use; response parses."""
    with pytest.raises(ValidationError):
        LLMMessage(
            role=LLMRole.user,
            content=[ToolUseBlock(id="tu_1", name="x", input={})],
        )
    with pytest.raises(ValidationError):
        LLMMessage(
            role=LLMRole.assistant,
            content=[ToolResultBlock(tool_use_id="tu_1", content="x")],
        )

    resp = LLMResponse(
        content=[
            TextBlock(text="See screenshot"),
            ImageBlock(media_type="image/png", data_or_ref="s3://bucket/frame.png"),
        ],
        stop_reason=StopReason.end_turn,
        usage=Usage(tokens_in=100, tokens_out=25, cache_read_tokens=50),
        model="claude-sonnet-4-6",
    )
    assert LLMResponse.model_validate_json(resp.model_dump_json()) == resp
