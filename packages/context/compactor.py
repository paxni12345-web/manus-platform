"""Multi-stage context compactor triggered above token budget threshold.

Stage 1 prunes stale tool outputs and deduplicates repeated observations;
stage 2 slices history and summarizes dropped turns while preserving key state.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from packages.config.limits import CONTEXT_COMPACTION_THRESHOLD
from packages.context.dedupe import dedupe_observations, dedupe_strings
from packages.context.history_window import select_history_window
from packages.context.summarizer import HistorySummarizer
from packages.context.token_budget import TokenAllocation, TokenBudgetTracker
from packages.context.tool_result_pruner import prune_old_tool_results
from packages.contracts.llm import (
    LLMMessage,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    validate_tool_pairs,
)
from packages.contracts.plan import Plan
from packages.contracts.tool import ToolSpec
from packages.llm.base import LLMProvider

_PATH_RE = re.compile(
    r"(?<!\w)(?:[./~]?(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]{1,10})\b"
)
_ERROR_LINE_RE = re.compile(
    r"(?:Traceback|Error:|Exception:|FAILED|AssertionError)[^\n]*"
)
_SUMMARY_HEADER = "[CONTEXT COMPACTION SUMMARY]"


@dataclass(frozen=True, slots=True)
class CompactionResult:
    """Outcome of running multi-stage context compaction."""

    compacted: bool
    stage: str
    messages: list[LLMMessage]
    summary: str
    before: TokenAllocation
    after: TokenAllocation
    preserved_files: tuple[str, ...] = field(default_factory=tuple)
    preserved_errors: tuple[str, ...] = field(default_factory=tuple)


def _extract_files_and_errors(
    messages: Sequence[LLMMessage],
    explicit_files: Sequence[str],
    explicit_errors: Sequence[str],
) -> tuple[list[str], list[str]]:
    """Collect deduplicated workspace paths and encountered errors."""
    files = list(explicit_files)
    errors = list(explicit_errors)
    for message in messages:
        for block in message.content:
            if isinstance(block, TextBlock):
                files.extend(_PATH_RE.findall(block.text))
                errors.extend(_ERROR_LINE_RE.findall(block.text))
            elif isinstance(block, ToolUseBlock):
                for value in block.input.values():
                    if isinstance(value, str):
                        files.extend(_PATH_RE.findall(value))
            elif isinstance(block, ToolResultBlock):
                block_text = (
                    block.content
                    if isinstance(block.content, str)
                    else json.dumps(block.content, ensure_ascii=False)
                )
                files.extend(_PATH_RE.findall(block_text))
                if block.is_error:
                    err_lines = block_text.strip().splitlines()
                    if err_lines:
                        errors.append(err_lines[0][:240])
    return dedupe_strings(files)[:16], dedupe_strings(errors)[:10]


def _format_structured_summary(
    *,
    goal: str,
    plan: Plan | None,
    facts: Sequence[str],
    file_paths: Sequence[str],
    errors: Sequence[str],
    narrative: str,
) -> str:
    """Build deterministic compacted summary preserving must-keep items."""
    lines: list[str] = [_SUMMARY_HEADER]
    if goal.strip():
        lines.append(f"Goal: {goal.strip()}")
    if plan is not None and plan.items:
        lines.append("Plan:")
        for item in plan.items:
            lines.append(f"- [{item.status.value}] {item.id}: {item.text}")
    clean_facts = dedupe_strings(facts)
    if clean_facts:
        lines.append("Key Facts:")
        lines.extend(f"- {fact}" for fact in clean_facts)
    if file_paths:
        lines.append("File Paths: " + ", ".join(file_paths))
    if errors:
        lines.append("Encountered Errors:")
        lines.extend(f"- {err}" for err in errors)
    if narrative.strip():
        lines.append("History Summary:")
        lines.append(narrative.strip())
    return "\n".join(lines)


class ContextCompactor:
    """Coordinates threshold check, pruning, deduplication, and summarization."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        context_window: int = 200_000,
        reserve_output_tokens: int = 0,
        compaction_threshold: float = CONTEXT_COMPACTION_THRESHOLD,
        keep_recent_messages: int = 4,
        min_recent_turns: int = 2,
    ) -> None:
        self._tracker = TokenBudgetTracker(
            context_window=context_window,
            reserve_output_tokens=reserve_output_tokens,
            compaction_threshold=compaction_threshold,
        )
        self._summarizer = HistorySummarizer(provider=provider)
        self._keep_recent_messages = max(0, keep_recent_messages)
        self._min_recent_turns = max(1, min_recent_turns)

    async def compact(
        self,
        messages: Sequence[LLMMessage],
        *,
        compaction_prompt: str,
        system_prompt: str = "",
        tools: Sequence[ToolSpec] = (),
        notes: str = "",
        goal: str = "",
        plan: Plan | None = None,
        facts: Sequence[str] = (),
        file_paths: Sequence[str] = (),
        errors: Sequence[str] = (),
        max_summary_tokens: int = 1024,
        force: bool = False,
    ) -> CompactionResult:
        """Compact history when token utilization exceeds threshold or force=True."""
        before = self._tracker.measure(
            system=system_prompt, tools=tools, notes=notes, history=messages
        )
        if not force and not self._tracker.should_compact(before):
            return CompactionResult(
                compacted=False,
                stage="none",
                messages=list(messages),
                summary="",
                before=before,
                after=before,
            )

        pruned = prune_old_tool_results(
            messages, keep_recent_messages=self._keep_recent_messages
        )
        deduped = dedupe_observations(
            pruned.messages,
            keep_recent_messages=min(2, self._keep_recent_messages),
        )
        after_stage1 = self._tracker.measure(
            system=system_prompt, tools=tools, notes=notes, history=deduped.messages
        )
        if not force and not self._tracker.should_compact(after_stage1):
            return CompactionResult(
                compacted=True,
                stage="prune_dedupe",
                messages=deduped.messages,
                summary="",
                before=before,
                after=after_stage1,
            )

        kept_files, kept_errors = _extract_files_and_errors(
            messages, file_paths, errors
        )
        summary_reserve = max(
            256, min(max_summary_tokens, before.history_budget_tokens)
        )
        recent_budget = max(0, before.history_budget_tokens - summary_reserve)
        window = select_history_window(
            deduped.messages,
            max_tokens=recent_budget,
            min_recent_turns=self._min_recent_turns,
            preserve_first_user=False,
        )
        summary_source = window.dropped_messages or deduped.messages
        narrative_res = await self._summarizer.summarize(
            summary_source,
            compaction_prompt=compaction_prompt,
            goal=goal,
            plan=plan,
            file_paths=kept_files,
            recent_errors=kept_errors,
            max_summary_tokens=max_summary_tokens,
        )
        structured = _format_structured_summary(
            goal=goal,
            plan=plan,
            facts=facts,
            file_paths=kept_files,
            errors=kept_errors,
            narrative=narrative_res.summary,
        )
        summary_msg = LLMMessage(
            role=LLMRole.user, content=[TextBlock(text=structured)]
        )
        kept = window.kept_messages if window.dropped_messages else []
        compacted_messages = [summary_msg, *kept]
        validate_tool_pairs(compacted_messages, require_complete=True)
        after_stage2 = self._tracker.measure(
            system=system_prompt,
            tools=tools,
            notes=notes,
            history=compacted_messages,
        )
        return CompactionResult(
            compacted=True,
            stage="summarize",
            messages=compacted_messages,
            summary=structured,
            before=before,
            after=after_stage2,
            preserved_files=tuple(kept_files),
            preserved_errors=tuple(kept_errors),
        )
