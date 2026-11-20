"""Age-based pruning for oversized tool outputs and old browser screenshots.

Callers: packages/context/compactor.py and ContextManager.
Constraints: Preserves tool_use_id pairing, error lines, and workspace file refs.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from packages.config.limits import MAX_TOOL_OUTPUT_BYTES
from packages.contracts.llm import (
    ContentBlock,
    ImageBlock,
    LLMMessage,
    TextBlock,
    ToolResultBlock,
)

_PATH_REF_RE = re.compile(r"(?:/workspace/[A-Za-z0-9._/\-]+|\.agent/[A-Za-z0-9._/\-]+)")
_ERROR_LINE_RE = re.compile(
    r"^.*(?:error|exception|traceback|failed|denied|timeout).*$",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass(frozen=True, slots=True)
class PruneResult:
    """Outcome of pruning aged images and verbose old tool results."""

    messages: list[LLMMessage]
    pruned_images: int
    pruned_tool_results: int
    saved_chars: int


def _summarize_tool_text(
    text: str, *, max_chars: int, is_error: bool
) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False

    refs = list(dict.fromkeys(_PATH_REF_RE.findall(text)))[:5]
    errors = list(dict.fromkeys(_ERROR_LINE_RE.findall(text)))[:3]

    head_len = max(120, max_chars // 2)
    tail_len = max(80, max_chars // 4)
    head = text[:head_len].rstrip()
    tail = text[-tail_len:].lstrip()

    parts = [head]
    omitted = max(0, len(text) - len(head) - len(tail))
    label = "error output" if is_error else "tool output"
    parts.append(f"\n[... pruned {omitted} chars of aged {label} ...]\n")
    parts.append(tail)
    if errors:
        parts.append("\n[Error signals: " + " | ".join(e[:160] for e in errors) + "]")
    if refs:
        parts.append("\n[File refs: " + ", ".join(refs) + "]")

    compact = "".join(parts)
    if len(compact) >= len(text):
        return text[:max_chars], True
    return compact, True


def _serialize_result_content(content: str | list[dict[str, object]]) -> str:
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False, sort_keys=True)


def prune_old_tool_results(
    messages: Sequence[LLMMessage],
    *,
    keep_recent_messages: int = 4,
    aged_max_chars: int = 600,
    hard_cap_bytes: int = MAX_TOOL_OUTPUT_BYTES,
) -> PruneResult:
    """Compact old images and verbose tool results while keeping recent turns intact."""
    if keep_recent_messages < 0 or aged_max_chars < 200 or hard_cap_bytes <= 0:
        raise ValueError("Invalid pruning bounds")

    total = len(messages)
    cutoff = max(0, total - keep_recent_messages)
    updated: list[LLMMessage] = []
    pruned_images = 0
    pruned_results = 0
    saved_chars = 0

    for idx, msg in enumerate(messages):
        is_aged = idx < cutoff
        new_blocks: list[ContentBlock] = []
        changed = False

        for block in msg.content:
            if isinstance(block, ImageBlock) and is_aged:
                replacement = TextBlock(
                    text=(
                        f"[Pruned old image ({block.media_type}): {block.data_or_ref}]"
                    )
                )
                saved_chars += max(0, len(block.data_or_ref) - len(replacement.text))
                new_blocks.append(replacement)
                pruned_images += 1
                changed = True
                continue

            if isinstance(block, ToolResultBlock):
                raw_text = _serialize_result_content(block.content)
                char_budget = aged_max_chars if is_aged else hard_cap_bytes
                if len(raw_text.encode("utf-8")) > hard_cap_bytes or (
                    is_aged and len(raw_text) > char_budget
                ):
                    target = min(char_budget, hard_cap_bytes)
                    compact, did_prune = _summarize_tool_text(
                        raw_text, max_chars=target, is_error=block.is_error
                    )
                    if did_prune:
                        saved_chars += max(0, len(raw_text) - len(compact))
                        new_blocks.append(block.model_copy(update={"content": compact}))
                        pruned_results += 1
                        changed = True
                        continue

            new_blocks.append(block)

        updated.append(
            msg.model_copy(update={"content": new_blocks}) if changed else msg
        )

    return PruneResult(
        messages=updated,
        pruned_images=pruned_images,
        pruned_tool_results=pruned_results,
        saved_chars=saved_chars,
    )


__all__ = ["PruneResult", "prune_old_tool_results"]
