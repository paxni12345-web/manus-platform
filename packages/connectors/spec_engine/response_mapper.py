"""JSONPath/JMESPath response mapper with safe missing-field handling and truncation.

Callers: SpecConnector tool execution.
Constraints: Missing fields return None rather than raising; output is truncated
to max_chars.
"""

from __future__ import annotations

import json
from typing import Any

import jmespath  # type: ignore[import-untyped]

from packages.connectors.spec_engine.schema import SpecResponseConfig


def _normalize_expr(expr: str) -> str:
    stripped = expr.strip()
    if stripped.startswith("$."):
        return stripped[2:]
    if stripped == "$":
        return "@"
    return stripped


def extract_expression(data: Any, expr: str | None) -> Any:
    """Safely evaluate a JMESPath or JSONPath-like expression on data."""
    if not expr or data is None:
        return data
    normalized = _normalize_expr(expr)
    if normalized == "@":
        return data
    try:
        return jmespath.search(normalized, data)
    except jmespath.exceptions.JMESPathError:
        return None


def map_response(
    data: Any,
    config: SpecResponseConfig | None = None,
) -> Any:
    """Transform a raw API response according to SpecResponseConfig."""
    if config is None:
        return data

    base = extract_expression(data, config.extract) if config.extract else data
    if not config.fields:
        return base

    if isinstance(base, list):
        return [_project_fields(item, config.fields) for item in base]
    return _project_fields(base, config.fields)


def _project_fields(item: Any, fields: dict[str, str]) -> dict[str, Any]:
    if not isinstance(item, (dict, list)):
        return {out_key: None for out_key in fields}
    projected: dict[str, Any] = {}
    for out_key, path_expr in fields.items():
        projected[out_key] = extract_expression(item, path_expr)
    return projected


def format_and_truncate(
    payload: Any,
    *,
    max_chars: int = 16000,
) -> str:
    """Serialize mapped payload to compact JSON and truncate to max_chars."""
    if isinstance(payload, str):
        text = payload
    else:
        text = json.dumps(payload, ensure_ascii=False, default=str)
    if len(text) <= max_chars:
        return text
    suffix = "\n...[truncated]"
    keep = max(0, max_chars - len(suffix))
    return f"{text[:keep]}{suffix}"


__all__ = ["extract_expression", "format_and_truncate", "map_response"]
