"""Convert canonical ToolSpec JSON Schemas into Anthropic/Gemini/OpenAI tool defs.

Callers: Anthropic, Gemini, OpenAI-compat, and mock/replay providers.
Constraints: Resolves local $defs/$ref safely and strips vendor-unsupported keywords.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from typing import Any, Final

from packages.contracts.common import JsonDict
from packages.contracts.tool import ToolSpec

_STRIP_COMMON_KEYS: Final[frozenset[str]] = frozenset(
    {"$schema", "$id", "$defs", "definitions", "examples"}
)
_STRIP_GEMINI_KEYS: Final[frozenset[str]] = frozenset(
    {
        "$schema",
        "$id",
        "$defs",
        "definitions",
        "additionalProperties",
        "default",
        "examples",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "propertyNames",
    }
)


def _lookup_local_ref(ref: str, defs: Mapping[str, Any]) -> dict[str, Any] | None:
    """Resolve #/$defs/<name> or #/definitions/<name> references when present."""
    for prefix in ("#/$defs/", "#/definitions/"):
        if ref.startswith(prefix):
            target_name = ref[len(prefix) :]
            target = defs.get(target_name)
            if isinstance(target, Mapping):
                return deepcopy(dict(target))
    return None


def _resolve_node(
    node: Any,
    defs: Mapping[str, Any],
    seen_refs: frozenset[str],
    *,
    strip_keys: frozenset[str],
) -> Any:
    """Recursively inline $ref definitions and strip disallowed schema metadata keys."""
    if isinstance(node, list):
        return [
            _resolve_node(item, defs, seen_refs, strip_keys=strip_keys) for item in node
        ]
    if not isinstance(node, Mapping):
        return node

    ref = node.get("$ref")
    if isinstance(ref, str) and ref not in seen_refs:
        resolved = _lookup_local_ref(ref, defs)
        if resolved is not None:
            merged = {**resolved, **{k: v for k, v in node.items() if k != "$ref"}}
            return _resolve_node(
                merged,
                defs,
                seen_refs | {ref},
                strip_keys=strip_keys,
            )

    cleaned: JsonDict = {}
    for key, value in node.items():
        if key in strip_keys:
            continue
        cleaned[key] = _resolve_node(value, defs, seen_refs, strip_keys=strip_keys)
    return cleaned


def normalize_json_schema(schema: Mapping[str, Any]) -> JsonDict:
    """Inline local $defs/$ref and normalize top-level object schema metadata."""
    defs: dict[str, Any] = {}
    for key in ("$defs", "definitions"):
        raw_defs = schema.get(key)
        if isinstance(raw_defs, Mapping):
            defs.update({str(k): v for k, v in raw_defs.items()})

    resolved = _resolve_node(
        dict(schema),
        defs,
        frozenset(),
        strip_keys=_STRIP_COMMON_KEYS,
    )
    if not isinstance(resolved, dict):
        return {"type": "object", "properties": {}}
    resolved.setdefault("type", "object")
    return resolved


def _adapt_gemini_node(node: Any) -> Any:
    """Adapt resolved JSON Schema node to Gemini function_declaration schema rules."""
    if isinstance(node, list):
        return [_adapt_gemini_node(item) for item in node]
    if not isinstance(node, Mapping):
        return node

    working = {k: v for k, v in node.items() if k not in _STRIP_GEMINI_KEYS}
    if "const" in working:
        const_val = working.pop("const")
        working.setdefault("enum", [const_val])

    if isinstance(working.get("anyOf"), list):
        variants = working.pop("anyOf")
        non_null = [
            v
            for v in variants
            if not (isinstance(v, Mapping) and v.get("type") == "null")
        ]
        had_null = len(non_null) < len(variants)
        if len(non_null) == 1 and isinstance(non_null[0], Mapping):
            merged = {**non_null[0], **working}
            if had_null:
                merged["nullable"] = True
            working = merged
        elif non_null:
            first = non_null[0]
            if isinstance(first, Mapping):
                working = {**first, **working}
                if had_null:
                    working["nullable"] = True

    out: JsonDict = {}
    for key, value in working.items():
        out[key] = _adapt_gemini_node(value)
    return out


def to_gemini_schema(schema: Mapping[str, Any]) -> JsonDict:
    """Convert JSON Schema to Gemini parameter schema dialect."""
    base = normalize_json_schema(schema)
    adapted = _adapt_gemini_node(base)
    return adapted if isinstance(adapted, dict) else {"type": "object"}


def to_anthropic_tool(spec: ToolSpec, *, cache_control: bool = False) -> JsonDict:
    """Convert a ToolSpec to Anthropic Messages API tool definition."""
    tool: JsonDict = {
        "name": spec.name,
        "description": spec.description,
        "input_schema": normalize_json_schema(spec.json_schema),
    }
    if cache_control:
        tool["cache_control"] = {"type": "ephemeral"}
    return tool


def to_anthropic_tools(
    specs: Sequence[ToolSpec],
    *,
    cache_last: bool = False,
) -> list[JsonDict]:
    """Convert a sequence of ToolSpecs into Anthropic tool definitions."""
    total = len(specs)
    return [
        to_anthropic_tool(spec, cache_control=cache_last and idx == total - 1)
        for idx, spec in enumerate(specs)
    ]


def to_openai_tool(spec: ToolSpec) -> JsonDict:
    """Convert a ToolSpec to OpenAI Chat Completions function tool schema."""
    return {
        "type": "function",
        "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": normalize_json_schema(spec.json_schema),
        },
    }


def to_openai_tools(specs: Sequence[ToolSpec]) -> list[JsonDict]:
    """Convert a sequence of ToolSpecs into OpenAI tool definitions."""
    return [to_openai_tool(spec) for spec in specs]


def to_gemini_declaration(spec: ToolSpec) -> JsonDict:
    """Convert a ToolSpec to a single Gemini function_declaration dict."""
    return {
        "name": spec.name,
        "description": spec.description,
        "parameters": to_gemini_schema(spec.json_schema),
    }


def to_gemini_tools(specs: Sequence[ToolSpec]) -> list[JsonDict]:
    """Convert ToolSpecs into Gemini tools wrapper list ([function_declarations])."""
    if not specs:
        return []
    return [{"function_declarations": [to_gemini_declaration(s) for s in specs]}]


def convert_tools_for_provider(
    specs: Sequence[ToolSpec],
    provider: str,
    *,
    cache_last: bool = False,
) -> list[JsonDict]:
    """Dispatch tool schema conversion for 'anthropic', 'gemini', or 'openai-compat'."""
    normalized = provider.strip().lower().replace("_", "-")
    if normalized == "anthropic":
        return to_anthropic_tools(specs, cache_last=cache_last)
    if normalized == "gemini":
        return to_gemini_tools(specs)
    if normalized in {"openai", "openai-compat"}:
        return to_openai_tools(specs)
    raise ValueError(f"Unsupported provider for tool schema conversion: {provider!r}")


__all__ = [
    "convert_tools_for_provider",
    "normalize_json_schema",
    "to_anthropic_tool",
    "to_anthropic_tools",
    "to_gemini_declaration",
    "to_gemini_schema",
    "to_gemini_tools",
    "to_openai_tool",
    "to_openai_tools",
]
