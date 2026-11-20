"""Offload oversized tool outputs to workspace files with concise summaries.

Small outputs below the byte threshold remain inline untouched.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from packages.config.limits import MAX_TOOL_OUTPUT_BYTES, TOOL_OUTPUT_PREVIEW_CHARS
from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.llm import ToolResultBlock

_NAME_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True, slots=True)
class OffloadOutcome:
    """Result of checking or offloading a tool output payload."""

    offloaded: bool
    content: str
    relative_path: str | None
    original_bytes: int
    original_chars: int


def _sanitize_hint(hint: str) -> str:
    """Convert an arbitrary label into a safe filename prefix."""
    cleaned = _NAME_SAFE_RE.sub("-", hint.strip()).strip("-.")
    return (cleaned[:40] or "output") if cleaned else "output"


def _build_offload_notice(
    text: str, *, relative_path: str, original_bytes: int, preview_chars: int
) -> str:
    """Construct compact head/tail summary pointing to the offloaded file."""
    head_len = max(120, min(len(text) // 3, preview_chars // 2))
    tail_len = max(80, min(len(text) // 4, preview_chars // 3))
    head = text[:head_len].rstrip()
    tail = text[-tail_len:].lstrip()
    line_count = text.count("\n") + 1
    return (
        f"[Offloaded large output ({original_bytes} bytes, {line_count} lines) "
        f"to {relative_path}]\n"
        f"--- head preview ---\n{head}\n"
        f"--- tail preview ---\n{tail}\n"
        f"[Read {relative_path} to inspect the full output.]"
    )


class FileOffloader:
    """Writes oversized tool outputs to `.agent/offload/` and returns summaries."""

    def __init__(
        self,
        workspace_root: str | Path,
        *,
        threshold_bytes: int = MAX_TOOL_OUTPUT_BYTES,
        preview_chars: int = TOOL_OUTPUT_PREVIEW_CHARS,
        offload_dir: str = ".agent/offload",
    ) -> None:
        self._root = Path(os.path.realpath(workspace_root))
        self._threshold_bytes = max(1, threshold_bytes)
        self._preview_chars = max(256, preview_chars)
        self._offload_rel = self._validate_rel(offload_dir)

    @staticmethod
    def _validate_rel(relative_path: str) -> str:
        """Validate workspace-relative path against traversal."""
        try:
            return validate_workspace_relative_path(relative_path.strip())
        except ValueError as exc:
            raise AppError(ErrorCode.PATH_TRAVERSAL, str(exc)) from exc

    def _confine(self, relative_path: str) -> Path:
        """Resolve a workspace-relative path strictly inside `self._root`."""
        clean = self._validate_rel(relative_path)
        target = Path(os.path.realpath(self._root / clean))
        if target != self._root and not target.is_relative_to(self._root):
            raise AppError(
                ErrorCode.PATH_TRAVERSAL,
                f"Offload path escapes workspace: {relative_path}",
            )
        return target

    def maybe_offload_text(
        self, text: str, *, name_hint: str = "output"
    ) -> OffloadOutcome:
        """Offload `text` if its UTF-8 size exceeds `threshold_bytes`."""
        size_bytes = len(text.encode("utf-8"))
        if size_bytes <= self._threshold_bytes:
            return OffloadOutcome(
                offloaded=False,
                content=text,
                relative_path=None,
                original_bytes=size_bytes,
                original_chars=len(text),
            )

        prefix = _sanitize_hint(name_hint)
        rel_path = f"{self._offload_rel}/{prefix}-{new_ulid()}.txt"
        target = self._confine(rel_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

        summary = _build_offload_notice(
            text,
            relative_path=rel_path,
            original_bytes=size_bytes,
            preview_chars=self._preview_chars,
        )
        return OffloadOutcome(
            offloaded=True,
            content=summary,
            relative_path=rel_path,
            original_bytes=size_bytes,
            original_chars=len(text),
        )

    def offload_tool_result(
        self, block: ToolResultBlock, *, name_hint: str | None = None
    ) -> tuple[ToolResultBlock, OffloadOutcome]:
        """Offload a `ToolResultBlock` when oversized, returning updated block."""
        hint = name_hint or block.tool_use_id or "tool"
        raw_text = (
            block.content
            if isinstance(block.content, str)
            else json.dumps(block.content, ensure_ascii=False)
        )
        outcome = self.maybe_offload_text(raw_text, name_hint=hint)
        if not outcome.offloaded:
            return block, outcome
        updated = block.model_copy(update={"content": outcome.content})
        return updated, outcome

    def read_offloaded(self, relative_path: str) -> str:
        """Read back an offloaded file confined inside the workspace."""
        target = self._confine(relative_path)
        return target.read_text(encoding="utf-8")
