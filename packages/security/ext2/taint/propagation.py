"""Conservative taint propagation across tool outputs, transforms, and messages."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.security_ext2 import TaintLabel, TaintSource
from packages.security.ext2.taint.labels import join_labels, make_label

_WEB_TOOL_PREFIXES: Final[tuple[str, ...]] = (
    "web_",
    "browser_",
    "http_",
    "fetch_",
    "search_web",
)
_FILE_TOOL_PREFIXES: Final[tuple[str, ...]] = (
    "file_read",
    "read_file",
    "upload_",
    "pdf_",
    "doc_",
)
_MEMORY_TOOL_PREFIXES: Final[tuple[str, ...]] = ("memory_", "recall_")
_SECRET_TOOL_PREFIXES: Final[tuple[str, ...]] = ("secret_", "vault_", "env_read")


class TaintedValue(BaseModel):
    """Runtime value paired with its immutable TaintLabel and provenance lineage."""

    model_config = ConfigDict(frozen=True)

    value: Any
    label: TaintLabel
    lineage: tuple[str, ...] = ()


def infer_tool_source(tool_name: str) -> TaintSource:
    """Infer conservative TaintSource for a tool's output based on tool name."""
    lower = tool_name.strip().lower()
    if lower.startswith(_SECRET_TOOL_PREFIXES):
        return TaintSource.secret
    if lower.startswith(_WEB_TOOL_PREFIXES):
        return TaintSource.untrusted_web
    if lower.startswith(_FILE_TOOL_PREFIXES):
        return TaintSource.untrusted_file
    if lower.startswith(_MEMORY_TOOL_PREFIXES):
        return TaintSource.memory
    return TaintSource.untrusted_tool


def propagate_tool_output(
    tool_name: str,
    output: Any,
    *,
    source: TaintSource | None = None,
    origin_ref: str = "",
) -> TaintedValue:
    """Attach conservative taint to a tool output payload."""
    resolved = source if source is not None else infer_tool_source(tool_name)
    ref = origin_ref or f"tool:{tool_name}"
    label = make_label(resolved, origin_ref=ref)
    return TaintedValue(value=output, label=label, lineage=(ref,))


def propagate_transform(
    inputs: Sequence[TaintedValue],
    new_value: Any,
    *,
    operation: str = "transform",
) -> TaintedValue:
    """Propagate taint across derived/summarized/transformed values conservatively."""
    joined = join_labels(*(item.label for item in inputs))
    lineage: list[str] = []
    for item in inputs:
        for step in item.lineage:
            if step not in lineage:
                lineage.append(step)
    lineage.append(f"op:{operation}")
    return TaintedValue(value=new_value, label=joined, lineage=tuple(lineage))


def propagate_message(parts: Sequence[TaintedValue], text: str) -> TaintedValue:
    """Combine multiple tainted message fragments into one labeled message."""
    return propagate_transform(parts, text, operation="message")


def propagate_tool_args(
    args: Mapping[str, Any],
    arg_labels: Mapping[str, TaintLabel],
) -> TaintLabel:
    """Join taint labels for all arguments supplied to a downstream tool call."""
    if not args and not arg_labels:
        return make_label(TaintSource.trusted_user)
    collected: list[TaintLabel] = []
    for key in args:
        collected.append(arg_labels.get(key, make_label(TaintSource.trusted_user)))
    for key, lbl in arg_labels.items():
        if key not in args:
            collected.append(lbl)
    return join_labels(*collected)
