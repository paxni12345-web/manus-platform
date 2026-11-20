"""Provider-specific message translators preserving system prompts and tool pairs.

Callers: Anthropic, Gemini, OpenAI-compat, and mock/replay providers.
Constraints: Validates tool_use/tool_result pairing via contracts.llm before encoding.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from packages.contracts.common import JsonDict
from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRequest,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    validate_tool_pairs,
)

_EPHEMERAL_CACHE: dict[str, str] = {"type": "ephemeral"}


@dataclass(frozen=True)
class AnthropicMessagesPayload:
    """Serialized Anthropic system prompt and alternating user/assistant messages."""

    system: str | list[JsonDict]
    messages: list[JsonDict]


def _parse_image_ref(data_or_ref: str, media_type: str) -> tuple[bool, str, str]:
    """Return (is_url, mime_type, payload_or_url) for an ImageBlock reference."""
    if data_or_ref.startswith(("http://", "https://", "gs://")):
        return True, media_type, data_or_ref
    if data_or_ref.startswith("data:") and ";base64," in data_or_ref:
        header, b64_data = data_or_ref.split(";base64,", 1)
        return False, (header[5:] or media_type), b64_data
    return False, media_type, data_or_ref


def extract_system_and_messages(request: LLMRequest) -> tuple[str, list[LLMMessage]]:
    """Validate tool pairing and fold inline system messages into system text."""
    validate_tool_pairs(request.messages, require_complete=True)
    sys_parts = [request.system] if request.system.strip() else []
    rest: list[LLMMessage] = []
    for msg in request.messages:
        if msg.role == LLMRole.system:
            sys_parts.extend(
                b.text for b in msg.content if isinstance(b, TextBlock) and b.text
            )
        else:
            rest.append(msg)
    return "\n\n".join(sys_parts), rest


def _serialize_anthropic_block(block: Any) -> JsonDict:
    if isinstance(block, TextBlock):
        return {"type": "text", "text": block.text}
    if isinstance(block, ToolUseBlock):
        return {
            "type": "tool_use",
            "id": block.id,
            "name": block.name,
            "input": dict(block.input),
        }
    if isinstance(block, ToolResultBlock):
        return {
            "type": "tool_result",
            "tool_use_id": block.tool_use_id,
            "content": block.content,
            "is_error": block.is_error,
        }
    if isinstance(block, ImageBlock):
        is_url, mime, payload = _parse_image_ref(block.data_or_ref, block.media_type)
        source = (
            {"type": "url", "url": payload}
            if is_url
            else {"type": "base64", "media_type": mime, "data": payload}
        )
        return {"type": "image", "source": source}
    raise TypeError(f"Unsupported Anthropic block: {type(block).__name__}")


def build_anthropic_messages(
    request: LLMRequest, *, cache_system: bool = False
) -> AnthropicMessagesPayload:
    """Convert LLMRequest into Anthropic system header and coalesced messages."""
    system_text, messages = extract_system_and_messages(request)
    breakpoints = set(request.cache_breakpoints)
    coalesced: list[JsonDict] = []

    for idx, msg in enumerate(messages):
        role = "assistant" if msg.role == LLMRole.assistant else "user"
        blocks = [_serialize_anthropic_block(b) for b in msg.content]
        if idx in breakpoints and blocks:
            blocks[-1] = {**blocks[-1], "cache_control": dict(_EPHEMERAL_CACHE)}
        if coalesced and coalesced[-1]["role"] == role:
            coalesced[-1]["content"].extend(blocks)
        else:
            coalesced.append({"role": role, "content": blocks})

    if not system_text:
        system_payload: str | list[JsonDict] = ""
    elif cache_system:
        system_payload = [
            {
                "type": "text",
                "text": system_text,
                "cache_control": dict(_EPHEMERAL_CACHE),
            }
        ]
    else:
        system_payload = system_text
    return AnthropicMessagesPayload(system=system_payload, messages=coalesced)


def build_gemini_messages(request: LLMRequest) -> tuple[str | None, list[JsonDict]]:
    """Convert LLMRequest into Gemini (system_instruction, contents) payload."""
    system_text, messages = extract_system_and_messages(request)
    tool_names: dict[str, str] = {}
    contents: list[JsonDict] = []

    for msg in messages:
        role = "model" if msg.role == LLMRole.assistant else "user"
        parts: list[JsonDict] = []
        for block in msg.content:
            if isinstance(block, TextBlock):
                parts.append({"text": block.text})
            elif isinstance(block, ToolUseBlock):
                tool_names[block.id] = block.name
                parts.append(
                    {
                        "function_call": {
                            "id": block.id,
                            "name": block.name,
                            "args": dict(block.input),
                        }
                    }
                )
            elif isinstance(block, ToolResultBlock):
                fn_name = tool_names.get(block.tool_use_id, block.tool_use_id)
                key = "error" if block.is_error else "result"
                parts.append(
                    {
                        "function_response": {
                            "name": fn_name,
                            "response": {key: block.content},
                        }
                    }
                )
            elif isinstance(block, ImageBlock):
                is_url, mime, payload = _parse_image_ref(
                    block.data_or_ref, block.media_type
                )
                part_key = "file_data" if is_url else "inline_data"
                val_key = "file_uri" if is_url else "data"
                parts.append({part_key: {"mime_type": mime, val_key: payload}})
        contents.append({"role": role, "parts": parts})
    return (system_text or None), contents


def _build_openai_assistant(msg: LLMMessage) -> JsonDict:
    texts = [b.text for b in msg.content if isinstance(b, TextBlock) and b.text]
    tool_calls = [
        {
            "id": b.id,
            "type": "function",
            "function": {
                "name": b.name,
                "arguments": json.dumps(b.input, ensure_ascii=False),
            },
        }
        for b in msg.content
        if isinstance(b, ToolUseBlock)
    ]
    entry: JsonDict = {
        "role": "assistant",
        "content": "\n".join(texts) if texts else None,
    }
    if tool_calls:
        entry["tool_calls"] = tool_calls
    return entry


def build_openai_messages(request: LLMRequest) -> list[JsonDict]:
    """Convert LLMRequest into OpenAI Chat Completions message dicts."""
    system_text, messages = extract_system_and_messages(request)
    out: list[JsonDict] = (
        [{"role": "system", "content": system_text}] if system_text else []
    )
    for msg in messages:
        if msg.role == LLMRole.assistant:
            out.append(_build_openai_assistant(msg))
            continue
        user_parts: list[JsonDict] = []
        has_image = False
        for block in msg.content:
            if isinstance(block, ToolResultBlock):
                text_out = (
                    block.content
                    if isinstance(block.content, str)
                    else json.dumps(block.content, ensure_ascii=False)
                )
                out.append(
                    {
                        "role": "tool",
                        "tool_call_id": block.tool_use_id,
                        "content": text_out,
                    }
                )
            elif isinstance(block, TextBlock):
                user_parts.append({"type": "text", "text": block.text})
            elif isinstance(block, ImageBlock):
                has_image = True
                is_url, mime, payload = _parse_image_ref(
                    block.data_or_ref, block.media_type
                )
                url = payload if is_url else f"data:{mime};base64,{payload}"
                user_parts.append({"type": "image_url", "image_url": {"url": url}})
        if user_parts:
            content: str | list[JsonDict] = (
                user_parts
                if has_image
                else "\n".join(str(p["text"]) for p in user_parts)
            )
            out.append({"role": "user", "content": content})
    return out


__all__ = [
    "AnthropicMessagesPayload",
    "build_anthropic_messages",
    "build_gemini_messages",
    "build_openai_messages",
    "extract_system_and_messages",
]
