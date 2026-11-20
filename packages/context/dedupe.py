"""Deduplication of repeated identical observations and facts in agent context.

Callers: packages/context/compactor.py and ContextManager.
Constraints: Preserves latest occurrence and keeps tool_use/tool_result pairs intact.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from packages.contracts.llm import (
    ContentBlock,
    LLMMessage,
    TextBlock,
    ToolResultBlock,
)

_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class DedupeResult:
    """Result of collapsing repeated identical observations across messages."""

    messages: list[LLMMessage]
    collapsed_blocks: int
    saved_chars: int


def _normalize_text(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", text.strip())


def _fingerprint(text: str) -> str:
    return hashlib.sha256(_normalize_text(text).encode("utf-8")).hexdigest()


def dedupe_strings(items: Sequence[str]) -> list[str]:
    """Return unique strings in original order based on whitespace-normalized text."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        norm = _normalize_text(item)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        result.append(item)
    return result


def dedupe_observations(
    messages: Sequence[LLMMessage],
    *,
    min_chars: int = 40,
    keep_recent_messages: int = 2,
) -> DedupeResult:
    """Collapse older repeated non-error tool results while retaining the newest."""
    if min_chars < 1 or keep_recent_messages < 0:
        raise ValueError("min_chars must be >= 1 and keep_recent_messages >= 0")

    cutoff = max(0, len(messages) - keep_recent_messages)
    seen_hashes: set[str] = set()
    reversed_output: list[LLMMessage] = []
    collapsed = 0
    saved_chars = 0

    # Walk backwards so the newest occurrence stays intact and older repeats collapse.
    for rev_idx, msg in enumerate(reversed(messages)):
        forward_idx = len(messages) - 1 - rev_idx
        is_aged = forward_idx < cutoff
        new_blocks: list[ContentBlock] = []
        changed = False

        for block in msg.content:
            if isinstance(block, ToolResultBlock):
                text = (
                    block.content
                    if isinstance(block.content, str)
                    else json.dumps(block.content, ensure_ascii=False, sort_keys=True)
                )
                if len(text) >= min_chars:
                    fp = _fingerprint(text)
                    if is_aged and not block.is_error and fp in seen_hashes:
                        notice = (
                            "[Duplicate observation collapsed; identical output "
                            "appears in a later step]"
                        )
                        saved_chars += max(0, len(text) - len(notice))
                        new_blocks.append(block.model_copy(update={"content": notice}))
                        collapsed += 1
                        changed = True
                        continue
                    seen_hashes.add(fp)
            elif isinstance(block, TextBlock) and len(block.text) >= min_chars:
                seen_hashes.add(_fingerprint(block.text))

            new_blocks.append(block)

        reversed_output.append(
            msg.model_copy(update={"content": new_blocks}) if changed else msg
        )

    reversed_output.reverse()
    return DedupeResult(
        messages=reversed_output,
        collapsed_blocks=collapsed,
        saved_chars=saved_chars,
    )


__all__ = ["DedupeResult", "dedupe_observations", "dedupe_strings"]
