"""Context engineering package public API and `ContextManager` facade."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packages.config.limits import (
    CONTEXT_COMPACTION_THRESHOLD,
    MAX_TOOL_OUTPUT_BYTES,
    TOOL_OUTPUT_PREVIEW_CHARS,
)
from packages.context.compactor import CompactionResult, ContextCompactor
from packages.context.dedupe import DedupeResult, dedupe_observations
from packages.context.file_offload import FileOffloader, OffloadOutcome
from packages.context.history_window import HistoryWindowResult, select_history_window
from packages.context.notes_manager import NoteEntry, NotesManager
from packages.context.prompt_layout import PromptLayoutResult, build_prompt_layout
from packages.context.relevance import (
    MemoryItem,
    ScoredMemoryItem,
    rank_relevant,
    score_relevance,
)
from packages.context.serializer import (
    deserialize_checkpoint,
    deserialize_snapshot,
    serialize_checkpoint,
    serialize_snapshot,
)
from packages.context.summarizer import HistorySummarizer, SummaryResult
from packages.context.token_budget import TokenAllocation, TokenBudgetTracker
from packages.context.tool_result_pruner import PruneResult, prune_old_tool_results
from packages.contracts.checkpoint import AgentStateSnapshot, Checkpoint
from packages.contracts.common import JsonDict
from packages.contracts.llm import LLMMessage, ToolResultBlock
from packages.contracts.plan import Plan
from packages.contracts.tool import ToolSpec
from packages.llm.base import LLMProvider


@dataclass(frozen=True, slots=True)
class PreparedContext:
    """Bundled prompt layout, optional compaction output, notes, and budget."""

    layout: PromptLayoutResult
    allocation: TokenAllocation
    compaction: CompactionResult | None = None
    selected_notes: tuple[NoteEntry, ...] = field(default_factory=tuple)


class ContextManager:
    """High-level facade coordinating budget, compaction, notes, and offload."""

    def __init__(
        self,
        *,
        workspace_root: str | Path | None = None,
        provider: LLMProvider | None = None,
        context_window: int = 200_000,
        reserve_output_tokens: int = 0,
        compaction_threshold: float = CONTEXT_COMPACTION_THRESHOLD,
        offload_threshold_bytes: int = MAX_TOOL_OUTPUT_BYTES,
        preview_chars: int = TOOL_OUTPUT_PREVIEW_CHARS,
    ) -> None:
        self.tracker = TokenBudgetTracker(
            context_window=context_window,
            reserve_output_tokens=reserve_output_tokens,
            compaction_threshold=compaction_threshold,
        )
        self.compactor = ContextCompactor(
            provider=provider,
            context_window=context_window,
            reserve_output_tokens=reserve_output_tokens,
            compaction_threshold=compaction_threshold,
        )
        self.notes = (
            NotesManager(workspace_root) if workspace_root is not None else None
        )
        self.offloader = (
            FileOffloader(
                workspace_root,
                threshold_bytes=offload_threshold_bytes,
                preview_chars=preview_chars,
            )
            if workspace_root is not None
            else None
        )

    def measure_budget(
        self,
        *,
        system: str = "",
        tools: Sequence[ToolSpec] = (),
        notes: str = "",
        history: Sequence[LLMMessage] = (),
        observation: str = "",
    ) -> TokenAllocation:
        """Compute current token utilization across prompt segments."""
        return self.tracker.measure(
            system=system,
            tools=tools,
            notes=notes,
            history=history,
            observation=observation,
        )

    def offload_tool_result(
        self, block: ToolResultBlock, *, name_hint: str | None = None
    ) -> tuple[ToolResultBlock, OffloadOutcome]:
        """Offload an oversized tool output if workspace offload is enabled."""
        if self.offloader is None:
            raw = (
                block.content
                if isinstance(block.content, str)
                else json.dumps(block.content, ensure_ascii=False)
            )
            size_bytes = len(raw.encode("utf-8"))
            outcome = OffloadOutcome(False, raw, None, size_bytes, len(raw))
            return block, outcome
        return self.offloader.offload_tool_result(block, name_hint=name_hint)

    async def prepare_context(
        self,
        *,
        model: str,
        system_prompt: str,
        history: Sequence[LLMMessage],
        compaction_prompt: str,
        tools: Sequence[ToolSpec] = (),
        plan: Plan | None = None,
        query: str = "",
        goal: str = "",
        facts: Sequence[str] = (),
        file_paths: Sequence[str] = (),
        errors: Sequence[str] = (),
        extra_notes: Sequence[str] = (),
        max_tokens: int = 4096,
        temperature: float = 0.0,
        force_compact: bool = False,
    ) -> PreparedContext:
        """Select relevant notes, compact over-budget history, and build request."""
        selected_notes: list[NoteEntry] = []
        note_blocks = list(extra_notes)
        if self.notes is not None:
            selected_notes = self.notes.select_for_context(query or goal)
            note_blocks.extend(NotesManager.format_entries(selected_notes))
        compaction = await self.compactor.compact(
            history,
            compaction_prompt=compaction_prompt,
            system_prompt=system_prompt,
            tools=tools,
            notes="\n\n".join(note_blocks),
            goal=goal,
            plan=plan,
            facts=facts,
            file_paths=file_paths,
            errors=errors,
            force=force_compact,
        )
        final_history = compaction.messages if compaction.compacted else list(history)
        layout = build_prompt_layout(
            model=model,
            system_prompt=system_prompt,
            tools=tools,
            plan=plan,
            notes=note_blocks,
            history=final_history,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return PreparedContext(
            layout=layout,
            allocation=compaction.after,
            compaction=compaction if compaction.compacted else None,
            selected_notes=tuple(selected_notes),
        )

    @staticmethod
    def dump_checkpoint(checkpoint: Checkpoint) -> JsonDict:
        """Serialize checkpoint state to JSON-safe dictionary."""
        return serialize_checkpoint(checkpoint)

    @staticmethod
    def load_checkpoint(raw: Mapping[str, Any] | str | bytes) -> Checkpoint:
        """Deserialize and migrate checkpoint state."""
        return deserialize_checkpoint(raw)

    @staticmethod
    def dump_snapshot(snapshot: AgentStateSnapshot) -> JsonDict:
        """Serialize agent snapshot state to JSON-safe dictionary."""
        return serialize_snapshot(snapshot)

    @staticmethod
    def load_snapshot(raw: Mapping[str, Any] | str | bytes) -> AgentStateSnapshot:
        """Deserialize agent snapshot state."""
        return deserialize_snapshot(raw)


__all__ = [
    "CompactionResult",
    "ContextCompactor",
    "ContextManager",
    "DedupeResult",
    "FileOffloader",
    "HistorySummarizer",
    "HistoryWindowResult",
    "MemoryItem",
    "NoteEntry",
    "NotesManager",
    "OffloadOutcome",
    "PreparedContext",
    "PromptLayoutResult",
    "PruneResult",
    "ScoredMemoryItem",
    "SummaryResult",
    "TokenAllocation",
    "TokenBudgetTracker",
    "build_prompt_layout",
    "dedupe_observations",
    "deserialize_checkpoint",
    "deserialize_snapshot",
    "prune_old_tool_results",
    "rank_relevant",
    "score_relevance",
    "select_history_window",
    "serialize_checkpoint",
    "serialize_snapshot",
]
