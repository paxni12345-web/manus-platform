"""Pydantic argument models and response hooks for Figma (figma).

Callers: SpecConnector extensions, unit tests.
Constraints: Wraps external output via packages.security.untrusted_wrapper.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "figma"


class GetFileArgs(BaseModel):
    """Input arguments for figma.get_file."""

    file_key: str = Field(description="Figma file key.")


class ListCommentsArgs(BaseModel):
    """Input arguments for figma.list_comments."""

    file_key: str = Field(description="Figma file key.")


class PostCommentArgs(BaseModel):
    """Input arguments for figma.post_comment."""

    file_key: str = Field(description="Figma file key.")
    message: str = Field(description="Comment message text.")


TOOL_ARG_MODELS: dict[str, type[BaseModel]] = {
    "get_file": GetFileArgs,
    "list_comments": ListCommentsArgs,
    "post_comment": PostCommentArgs,
}


def validate_tool_args(tool_name: str, raw_args: dict[str, Any]) -> dict[str, Any]:
    """Validate tool arguments using the connector's Pydantic model."""
    model_cls = TOOL_ARG_MODELS.get(tool_name)
    if model_cls is None:
        raise KeyError(f"Unknown tool: {tool_name!r}")
    return model_cls.model_validate(raw_args).model_dump(exclude_none=True)


def normalize_response(tool_name: str, payload: Any) -> Any:
    """Normalize raw provider response payload for consistent downstream use."""
    if isinstance(payload, dict):
        return {"tool": tool_name, "data": payload}
    if isinstance(payload, list):
        return {"tool": tool_name, "items": payload, "count": len(payload)}
    return {"tool": tool_name, "value": payload}


def truncate_output(text: str, *, max_chars: int = 16000) -> str:
    """Truncate serialized response text to max_chars."""
    if len(text) <= max_chars:
        return text
    suffix = "\n...[truncated]"
    keep = max(0, max_chars - len(suffix))
    return f"{text[:keep]}{suffix}"


def format_tool_output(
    tool_name: str,
    payload: Any,
    *,
    max_chars: int = 16000,
) -> str:
    """Normalize, truncate, and wrap external output as untrusted content."""
    normalized = normalize_response(tool_name, payload)
    serialized = json.dumps(normalized, ensure_ascii=False, default=str)
    bounded = truncate_output(serialized, max_chars=max_chars)
    return wrap_connector_output(
        bounded,
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = [
    "CONNECTOR_ID",
    "TOOL_ARG_MODELS",
    "format_tool_output",
    "normalize_response",
    "truncate_output",
    "validate_tool_args",
]
