"""Tool output truncation (>20KB head+tail) and workspace offloading.

Callers: ToolExecutor, shell_exec, file/web tools, and unit tests.
Constraints: Keeps UTF-8 bytes <= max_bytes and includes offload hint path.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from packages.config.limits import MAX_TOOL_OUTPUT_BYTES, TOOL_OUTPUT_PREVIEW_CHARS
from packages.contracts.common import JsonDict
from packages.security.path_guard import resolve_in_workspace
from packages.tools.base import ToolContext

logger = logging.getLogger(__name__)

DEFAULT_MAX_OUTPUT_BYTES: Final[int] = MAX_TOOL_OUTPUT_BYTES
DEFAULT_PREVIEW_CHARS: Final[int] = TOOL_OUTPUT_PREVIEW_CHARS
DEFAULT_OFFLOAD_DIR: Final[str] = ".agent/tool_outputs"

_SAFE_SEGMENT_RE: Final[re.Pattern[str]] = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True, slots=True)
class TruncatedOutput:
    """Outcome produced after checking/truncating a tool output payload."""

    was_truncated: bool
    content: str | JsonDict
    preview: str
    original_bytes: int
    kept_bytes: int
    offload_path: str | None = None
    storage_key: str | None = None


def _sanitize_segment(raw: str, *, fallback: str) -> str:
    cleaned = _SAFE_SEGMENT_RE.sub("-", raw.strip()).strip(".-")
    return (cleaned[:48] or fallback) if cleaned else fallback


def _slice_utf8(text: str, budget_bytes: int, *, from_end: bool = False) -> str:
    if budget_bytes <= 0:
        return ""
    encoded = text.encode("utf-8")
    if len(encoded) <= budget_bytes:
        return text
    chunk = encoded[-budget_bytes:] if from_end else encoded[:budget_bytes]
    return chunk.decode("utf-8", errors="ignore")


def _build_preview(text: str, max_chars: int = DEFAULT_PREVIEW_CHARS) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    if max_chars <= 3:
        return text[:max_chars]
    return f"{text[: max_chars - 3]}..."


def _write_confined_sync(workspace: Path, rel_path: str, text: str) -> None:
    target = resolve_in_workspace(rel_path, workspace)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_target = Path(f"{target}.tmp")
    tmp_target.write_text(text, encoding="utf-8")
    tmp_target.replace(target)


def truncate_text(
    text: str,
    *,
    max_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    head_ratio: float = 0.5,
    offload_path: str | None = None,
) -> TruncatedOutput:
    """Truncate text > max_bytes, keeping head+tail plus offload hint path."""
    if max_bytes <= 0:
        raise ValueError("max_bytes must be strictly positive")
    if not 0.1 <= head_ratio <= 0.9:
        raise ValueError("head_ratio must be within [0.1, 0.9]")

    raw_bytes = text.encode("utf-8")
    original_bytes = len(raw_bytes)
    if original_bytes <= max_bytes:
        return TruncatedOutput(
            was_truncated=False,
            content=text,
            preview=_build_preview(text),
            original_bytes=original_bytes,
            kept_bytes=original_bytes,
            offload_path=offload_path,
        )

    lines = text.count("\n") + 1
    note = (
        f"Full output ({original_bytes} bytes, {lines} lines) saved to "
        f"{offload_path} — inspect with file_read."
        if offload_path
        else f"Full output ({original_bytes} bytes, {lines} lines) truncated."
    )
    marker = f"\n\n... [OUTPUT TRUNCATED: {note}] ...\n\n"
    marker_bytes = len(marker.encode("utf-8"))

    if max_bytes <= marker_bytes + 32:
        clipped = _slice_utf8(note, max_bytes)
        return TruncatedOutput(
            was_truncated=True,
            content=clipped,
            preview=_build_preview(clipped),
            original_bytes=original_bytes,
            kept_bytes=len(clipped.encode("utf-8")),
            offload_path=offload_path,
        )

    remaining = max_bytes - marker_bytes
    head_budget = int(remaining * head_ratio)
    tail_budget = remaining - head_budget
    head = _slice_utf8(text, head_budget).rstrip()
    tail = _slice_utf8(text, tail_budget, from_end=True).lstrip()
    combined = f"{head}{marker}{tail}"
    kept_encoded = combined.encode("utf-8")
    if len(kept_encoded) > max_bytes:
        combined = _slice_utf8(combined, max_bytes)
        kept_encoded = combined.encode("utf-8")

    return TruncatedOutput(
        was_truncated=True,
        content=combined,
        preview=_build_preview(combined),
        original_bytes=original_bytes,
        kept_bytes=len(kept_encoded),
        offload_path=offload_path,
    )


async def _offload_full_text(
    text: str,
    *,
    ctx: ToolContext | None,
    rel_path: str,
    storage_key: str,
    content_type: str,
) -> tuple[str | None, str | None]:
    written_path: str | None = None
    written_key: str | None = None

    if ctx is not None and ctx.workspace_path is not None:
        try:
            await asyncio.to_thread(
                _write_confined_sync, ctx.workspace_path, rel_path, text
            )
            written_path = rel_path
        except Exception as exc:
            logger.warning("Failed workspace offload for %s: %s", rel_path, exc)

    if written_path is None and ctx is not None and ctx.sandbox is not None:
        try:
            await ctx.sandbox.write_file(rel_path, text, create_dirs=True)
            written_path = rel_path
        except Exception as exc:
            logger.warning("Failed sandbox offload for %s: %s", rel_path, exc)

    if ctx is not None and ctx.result_store is not None:
        try:
            written_key = await ctx.result_store.put_bytes(
                storage_key, text.encode("utf-8"), content_type=content_type
            )
        except Exception as exc:
            logger.warning("Failed store offload for %s: %s", storage_key, exc)

    return written_path, written_key


async def truncate_tool_output(
    output: str | JsonDict,
    *,
    ctx: ToolContext | None = None,
    tool_name: str = "tool",
    max_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    head_ratio: float = 0.5,
    offload_dir: str = DEFAULT_OFFLOAD_DIR,
) -> TruncatedOutput:
    """Truncate output > max_bytes and offload full text when a target exists."""
    if isinstance(output, str):
        serialized, ext = output, "txt"
    else:
        serialized = json.dumps(output, ensure_ascii=False, indent=2, default=str)
        ext = "json"

    encoded_len = len(serialized.encode("utf-8"))
    if encoded_len <= max_bytes:
        return TruncatedOutput(
            was_truncated=False,
            content=output,
            preview=_build_preview(serialized),
            original_bytes=encoded_len,
            kept_bytes=encoded_len,
        )

    safe_tool = _sanitize_segment(tool_name, fallback="tool")
    safe_step = _sanitize_segment(str(ctx.step_id) if ctx else "step", fallback="step")
    safe_task = _sanitize_segment(str(ctx.task_id) if ctx else "task", fallback="task")
    clean_dir = offload_dir.strip().strip("/") or DEFAULT_OFFLOAD_DIR
    rel_path = f"{clean_dir}/{safe_step}-{safe_tool}.{ext}"
    storage_key = f"tool-outputs/{safe_task}/{safe_step}-{safe_tool}.{ext}"
    mime = "application/json" if ext == "json" else "text/plain; charset=utf-8"

    written_path, written_key = await _offload_full_text(
        serialized,
        ctx=ctx,
        rel_path=rel_path,
        storage_key=storage_key,
        content_type=mime,
    )
    truncated = truncate_text(
        serialized,
        max_bytes=max_bytes,
        head_ratio=head_ratio,
        offload_path=written_path or rel_path,
    )
    return TruncatedOutput(
        was_truncated=truncated.was_truncated,
        content=truncated.content,
        preview=truncated.preview,
        original_bytes=truncated.original_bytes,
        kept_bytes=truncated.kept_bytes,
        offload_path=written_path or rel_path,
        storage_key=written_key,
    )


__all__ = [
    "DEFAULT_MAX_OUTPUT_BYTES",
    "DEFAULT_OFFLOAD_DIR",
    "DEFAULT_PREVIEW_CHARS",
    "TruncatedOutput",
    "truncate_text",
    "truncate_tool_output",
]
