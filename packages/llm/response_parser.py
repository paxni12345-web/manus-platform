"""Parse Anthropic, Gemini, and OpenAI responses into canonical LLMResponse.

Callers: Anthropic, Gemini, OpenAI-compat providers and streaming StreamAccumulator.
Constraints: Repairs truncated tool argument JSON safely; zero database imports.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any, Final

from packages.contracts.common import JsonDict
from packages.contracts.llm import (
    ContentBlock,
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)

_FENCE_RE: Final = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL | re.I)
_COMMA_RE: Final = re.compile(r",\s*([}\]])")
_USAGE_KEYS: Final[dict[str, tuple[str, ...]]] = {
    "anthropic": (
        "input_tokens",
        "output_tokens",
        "cache_read_input_tokens",
        "cache_creation_input_tokens",
    ),
    "gemini": tuple(
        "prompt_token_count candidates_token_count cached_content_token_count".split()
    ),
    "openai": tuple(
        "prompt_tokens completion_tokens prompt_tokens_details.cached_tokens".split()
    ),
}
_STOPS: Final[dict[str, dict[str, StopReason]]] = {
    "anthropic": {
        "end_turn": StopReason.end_turn,
        "tool_use": StopReason.tool_use,
        "max_tokens": StopReason.max_tokens,
        "stop_sequence": StopReason.stop_sequence,
        "refusal": StopReason.error,
    },
    "openai": {
        "stop": StopReason.end_turn,
        "tool_calls": StopReason.tool_use,
        "function_call": StopReason.tool_use,
        "length": StopReason.max_tokens,
        "content_filter": StopReason.error,
    },
    "gemini": {
        "MAX_TOKENS": StopReason.max_tokens,
        **dict.fromkeys(
            "SAFETY RECITATION BLOCKLIST PROHIBITED_CONTENT SPII".split(),
            StopReason.error,
        ),
    },
}
_RESP_META: Final[dict[str, tuple[str, str, str, str]]] = {
    "anthropic": ("stop_reason", "usage", "model", "id"),
    "gemini": ("finish_reason", "usage_metadata", "model_version", "response_id"),
    "openai": ("finish_reason", "usage", "model", "id"),
}


def read_field(obj: Any, key: str, default: Any = None) -> Any:
    """Read an attribute or mapping key uniformly from SDK objects or dicts."""
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return default if obj is None else getattr(obj, key, default)


def read_int_field(obj: Any, path: str | None) -> int:
    """Read an integer field or dotted path uniformly, defaulting to 0."""
    if not path:
        return 0
    cur = obj
    for part in path.split("."):
        cur = read_field(cur, part)
    return int(cur or 0)


def extract_usage(provider: str, raw_usage: Any) -> Usage:
    """Extract canonical Usage metrics from provider-native usage payload."""
    keys = _USAGE_KEYS[provider]
    vals = [
        read_int_field(raw_usage, keys[i] if i < len(keys) else None) for i in range(4)
    ]
    return Usage(
        tokens_in=vals[0],
        tokens_out=vals[1],
        cache_read_tokens=vals[2],
        cache_write_tokens=vals[3],
    )


_field = read_field


def _close_truncated_json(text: str) -> str:
    """Close open quotes, trailing separators, and unclosed JSON brackets."""
    out = text.rstrip().removesuffix("\\")
    stack: list[str] = []
    in_str = esc = False
    for ch in out:
        if esc:
            esc = False
        elif in_str:
            esc, in_str = ch == "\\", ch != '"'
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack and stack[-1] == ch:
            stack.pop()
    if in_str:
        out += '"'
    out = _COMMA_RE.sub(r"\1", out).rstrip()
    if out.endswith((":", ",")):
        out = f"{out} null" if out.endswith(":") else out[:-1].rstrip()
    return out + "".join(reversed(stack))


def try_repair_json_args(raw: str | Mapping[str, Any] | None) -> tuple[JsonDict, bool]:
    """Parse tool arguments JSON and repair truncated objects if needed."""
    if isinstance(raw, Mapping):
        return dict(raw), False
    stripped = (raw or "").strip()
    m = _FENCE_RE.match(stripped)
    text = m.group(1).strip() if m else stripped
    if not text:
        return {}, False
    trimmed = re.sub(r',\s*"[^"]*"?\s*$', "", text)
    cands = (text, _close_truncated_json(text), _close_truncated_json(trimmed))
    for idx, cand in enumerate(cands):
        try:
            if isinstance((parsed := json.loads(cand)), dict):
                return parsed, idx > 0
        except json.JSONDecodeError:
            continue
    return {"_raw": str(raw)}, True


def repair_json_args(raw: str | Mapping[str, Any] | None) -> JsonDict:
    """Parse or repair tool-call JSON arguments into a dictionary."""
    return try_repair_json_args(raw)[0]


def map_stop_reason(provider: str, raw: Any, *, has_tools: bool) -> StopReason:
    """Map provider finish/stop reason values into canonical StopReason."""
    raw_s = str(raw or "") if raw is not None else ""
    key = raw_s.split(".")[-1].upper() if provider == "gemini" else raw_s
    if key in (stops := _STOPS.get(provider, {})):
        return stops[key]
    return StopReason.tool_use if has_tools else StopReason.end_turn


def _tool_block(
    item: Any, fallback_id: str, args_key: str = "input", name_src: Any = None
) -> ToolUseBlock:
    src = item if name_src is None else name_src
    nm = _field(src, "name") or _field(item, "name") or ""
    cid = str(_field(item, "id") or fallback_id)
    return ToolUseBlock(
        id=cid, name=str(nm), input=repair_json_args(_field(src, args_key))
    )


def _finish(
    provider: str,
    blocks: list[ContentBlock],
    raw: Any,
    model: str,
    has_tools: bool,
    stop_obj: Any,
) -> LLMResponse:
    fin_key, u_key, mk, ik = _RESP_META[provider]
    usage = extract_usage(provider, _field(raw, u_key))
    stop = map_stop_reason(provider, _field(stop_obj, fin_key), has_tools=has_tools)
    return LLMResponse(
        content=blocks,
        stop_reason=stop,
        usage=usage,
        model=str(_field(raw, mk) or model),
        raw_id=_field(raw, ik),
    )


def parse_anthropic_response(raw: Any, *, model: str) -> LLMResponse:
    """Normalize an Anthropic Message SDK object or dict into LLMResponse."""
    blocks: list[ContentBlock] = []
    has_tools = False
    for idx, item in enumerate(_field(raw, "content", []) or []):
        if (bt := _field(item, "type")) == "text":
            blocks.append(TextBlock(text=str(_field(item, "text", ""))))
        elif bt == "tool_use":
            has_tools = True
            blocks.append(_tool_block(item, f"tool_{idx}"))
    return _finish("anthropic", blocks, raw, model, has_tools, raw)


def parse_gemini_response(raw: Any, *, model: str) -> LLMResponse:
    """Normalize a Google GenAI GenerateContentResponse or dict into LLMResponse."""
    first = cands[0] if (cands := _field(raw, "candidates", []) or []) else None
    blocks: list[ContentBlock] = []
    has_tools = False
    for idx, part in enumerate(_field(_field(first, "content"), "parts", []) or []):
        if _field(part, "thought", False):
            continue
        if isinstance((text := _field(part, "text")), str) and text:
            blocks.append(TextBlock(text=text))
        if (fc := _field(part, "function_call")) is not None:
            has_tools = True
            blocks.append(_tool_block(fc, f"gemini_call_{idx}", args_key="args"))
    return _finish("gemini", blocks, raw, model, has_tools, first)


def parse_openai_response(raw: Any, *, model: str) -> LLMResponse:
    """Normalize an OpenAI ChatCompletion response object or dict into LLMResponse."""
    first = cands[0] if (cands := _field(raw, "choices", []) or []) else None
    msg = _field(first, "message")
    blocks: list[ContentBlock] = []
    if isinstance((text := _field(msg, "content")), str) and text:
        blocks.append(TextBlock(text=text))
    tcalls = _field(msg, "tool_calls", []) or []
    for idx, call in enumerate(tcalls):
        blocks.append(
            _tool_block(
                call, f"openai_call_{idx}", "arguments", _field(call, "function")
            )
        )
    return _finish("openai", blocks, raw, model, bool(tcalls), first)


__all__ = [
    "extract_usage",
    "map_stop_reason",
    "parse_anthropic_response",
    "parse_gemini_response",
    "parse_openai_response",
    "read_field",
    "read_int_field",
    "repair_json_args",
    "try_repair_json_args",
]
