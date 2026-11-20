"""Unit tests for packages/llm/response_parser.py."""

from __future__ import annotations

import pytest

from packages.contracts.llm import StopReason, TextBlock, ToolUseBlock
from packages.llm.response_parser import (
    parse_anthropic_response,
    parse_gemini_response,
    parse_openai_response,
    try_repair_json_args,
)


@pytest.mark.unit
def test_try_repair_json_args_handles_fences_truncation_and_fallback() -> None:
    """Repairs fenced, trailing-comma, and truncated JSON tool arguments."""
    parsed, repaired = try_repair_json_args('```json\n{"a": 1}\n```')
    assert parsed == {"a": 1}
    assert repaired is False

    truncated, did_repair = try_repair_json_args('{"path": "/tmp/a.txt", "items": [1, ')
    assert did_repair is True
    assert truncated["path"] == "/tmp/a.txt"
    assert truncated["items"] == [1]

    unrecoverable, fallback_rep = try_repair_json_args("not-json-at-all")
    assert fallback_rep is True
    assert unrecoverable == {"_raw": "not-json-at-all"}


@pytest.mark.unit
def test_parse_anthropic_gemini_and_openai_responses() -> None:
    """Normalizes Anthropic, Gemini, and OpenAI payloads to canonical LLMResponse."""
    anth_raw = {
        "id": "msg_1",
        "model": "claude-sonnet-4-6",
        "stop_reason": "tool_use",
        "usage": {
            "input_tokens": 100,
            "output_tokens": 25,
            "cache_read_input_tokens": 40,
            "cache_creation_input_tokens": 10,
        },
        "content": [
            {"type": "text", "text": "Checking"},
            {
                "type": "tool_use",
                "id": "tu_1",
                "name": "read_file",
                "input": {"path": "a"},
            },
        ],
    }
    anth = parse_anthropic_response(anth_raw, model="claude-sonnet-4-6")
    assert anth.stop_reason == StopReason.tool_use
    assert anth.usage.cache_read_tokens == 40
    assert isinstance(anth.content[0], TextBlock)
    assert isinstance(anth.content[1], ToolUseBlock)

    gem_raw = {
        "response_id": "resp_g1",
        "model_version": "gemini-2.5-pro",
        "usage_metadata": {"prompt_token_count": 50, "candidates_token_count": 12},
        "candidates": [
            {
                "finish_reason": "MAX_TOKENS",
                "content": {
                    "parts": [
                        {"thought": True, "text": "secret reasoning"},
                        {"text": "Final answer"},
                    ]
                },
            }
        ],
    }
    gem = parse_gemini_response(gem_raw, model="gemini-2.5-pro")
    assert gem.stop_reason == StopReason.max_tokens
    assert [b.text for b in gem.content if isinstance(b, TextBlock)] == ["Final answer"]

    oai_raw = {
        "id": "chatcmpl_1",
        "model": "gpt-4o",
        "usage": {
            "prompt_tokens": 30,
            "completion_tokens": 10,
            "prompt_tokens_details": {"cached_tokens": 5},
        },
        "choices": [
            {
                "finish_reason": "tool_calls",
                "message": {
                    "content": "Calling tool",
                    "tool_calls": [
                        {
                            "id": "call_9",
                            "function": {
                                "name": "shell_exec",
                                "arguments": '{"cmd":"ls"',
                            },
                        }
                    ],
                },
            }
        ],
    }
    oai = parse_openai_response(oai_raw, model="gpt-4o")
    assert oai.stop_reason == StopReason.tool_use
    assert oai.usage.cache_read_tokens == 5
    assert isinstance(oai.content[1], ToolUseBlock)
    assert oai.content[1].input == {"cmd": "ls"}
