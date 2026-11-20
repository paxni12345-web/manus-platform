"""Conversation history summarizer invoked during multi-stage compaction.

Callers: packages/context/compactor.py and ContextManager.
Constraints: Accepts compaction_prompt explicitly per ADR-002; never imports agent_core.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRequest,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from packages.contracts.plan import Plan
from packages.llm.base import LLMProvider, estimate_text_tokens

SummarizeCallable = Callable[[str, str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class SummaryResult:
    """Output produced after summarizing dropped conversation turns."""

    summary: str
    source_chars: int
    summary_chars: int
    source_tokens: int
    summary_tokens: int
    used_llm: bool


def render_transcript(messages: Sequence[LLMMessage]) -> str:
    """Render structured LLMMessage turns into a plain transcript for summarization."""
    lines: list[str] = []
    for idx, msg in enumerate(messages, start=1):
        role = msg.role.value.upper()
        parts: list[str] = []
        for block in msg.content:
            if isinstance(block, TextBlock):
                parts.append(block.text)
            elif isinstance(block, ToolUseBlock):
                args = json.dumps(block.input, sort_keys=True, ensure_ascii=False)
                parts.append(f"CALL {block.name}({args[:300]})")
            elif isinstance(block, ToolResultBlock):
                raw = (
                    block.content
                    if isinstance(block.content, str)
                    else json.dumps(block.content, ensure_ascii=False)
                )
                status = "ERROR" if block.is_error else "OK"
                parts.append(f"RESULT[{status}]: {raw[:600]}")
            elif isinstance(block, ImageBlock):
                parts.append(f"IMAGE({block.media_type}: {block.data_or_ref})")
        lines.append(f"[{idx}] {role}: " + " | ".join(parts))
    return "\n".join(lines)


def extractive_summarize(
    messages: Sequence[LLMMessage],
    *,
    goal: str = "",
    plan: Plan | None = None,
    file_paths: Sequence[str] = (),
    recent_errors: Sequence[str] = (),
    max_chars: int = 1_500,
) -> str:
    """Build a deterministic extractive summary without calling an LLM."""
    sections: list[str] = []
    if goal.strip():
        sections.append(f"Goal: {goal.strip()[:300]}")
    if plan is not None and plan.items:
        plan_lines = [f"- [{i.status.value}] {i.text}" for i in plan.items[:12]]
        sections.append("Plan:\n" + "\n".join(plan_lines))
    if file_paths:
        sections.append("Files: " + ", ".join(list(file_paths)[:20]))
    if recent_errors:
        sections.append(
            "Recent errors: " + " | ".join(e.strip()[:160] for e in recent_errors[:5])
        )

    highlights: list[str] = []
    for msg in messages:
        for block in msg.content:
            if isinstance(block, ToolUseBlock):
                highlights.append(f"ran {block.name}")
            elif isinstance(block, TextBlock) and block.text.strip():
                highlights.append(block.text.strip().splitlines()[0][:140])
    if highlights:
        unique_steps = list(dict.fromkeys(highlights))[-6:]
        sections.append("Actions: " + "; ".join(unique_steps))

    combined = "\n".join(sections).strip() or "No prior conversation history."
    return combined[:max_chars]


class HistorySummarizer:
    """Summarizes compacted history turns using an injected LLM or fallback."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        summarize_fn: SummarizeCallable | None = None,
        model: str = "claude-haiku-4-5",
    ) -> None:
        self._provider = provider
        self._summarize_fn = summarize_fn
        self._model = model

    async def summarize(
        self,
        messages: Sequence[LLMMessage],
        *,
        compaction_prompt: str,
        goal: str = "",
        plan: Plan | None = None,
        file_paths: Sequence[str] = (),
        recent_errors: Sequence[str] = (),
        max_summary_tokens: int = 1024,
    ) -> SummaryResult:
        """Summarize messages while preserving goal, plan, file paths, and errors."""
        if not compaction_prompt or not compaction_prompt.strip():
            raise ValueError("compaction_prompt must be non-empty (ADR-002)")

        transcript = render_transcript(messages)
        source_chars = len(transcript)
        source_tokens = estimate_text_tokens(transcript)
        user_payload = self._build_user_payload(
            transcript=transcript,
            goal=goal,
            plan=plan,
            file_paths=file_paths,
            recent_errors=recent_errors,
        )

        summary_text = ""
        used_llm = False
        if self._summarize_fn is not None:
            summary_text = (
                await self._summarize_fn(compaction_prompt, user_payload)
            ).strip()
            used_llm = bool(summary_text)
        elif self._provider is not None:
            req = LLMRequest(
                model=self._model,
                system=compaction_prompt.strip(),
                messages=[
                    LLMMessage(
                        role=LLMRole.user, content=[TextBlock(text=user_payload)]
                    )
                ],
                max_tokens=max_summary_tokens,
                temperature=0.0,
            )
            resp = await self._provider.chat(req)
            summary_text = "\n".join(
                b.text for b in resp.content if isinstance(b, TextBlock)
            ).strip()
            used_llm = bool(summary_text)

        if not summary_text or (
            source_chars > 200 and len(summary_text) >= source_chars
        ):
            max_fallback = max(120, source_chars - 1) if source_chars > 200 else 800
            summary_text = extractive_summarize(
                messages,
                goal=goal,
                plan=plan,
                file_paths=file_paths,
                recent_errors=recent_errors,
                max_chars=max_fallback,
            )

        return SummaryResult(
            summary=summary_text,
            source_chars=source_chars,
            summary_chars=len(summary_text),
            source_tokens=source_tokens,
            summary_tokens=estimate_text_tokens(summary_text),
            used_llm=used_llm,
        )

    @staticmethod
    def _build_user_payload(
        *,
        transcript: str,
        goal: str,
        plan: Plan | None,
        file_paths: Sequence[str],
        recent_errors: Sequence[str],
    ) -> str:
        parts: list[str] = []
        if goal.strip():
            parts.append(f"Goal:\n{goal.strip()}")
        if plan is not None and plan.items:
            lines = [f"- [{i.status.value}] {i.text}" for i in plan.items]
            parts.append("Current Plan:\n" + "\n".join(lines))
        if file_paths:
            parts.append("Known Files:\n" + "\n".join(f"- {p}" for p in file_paths))
        if recent_errors:
            parts.append(
                "Recent Errors:\n" + "\n".join(f"- {e}" for e in recent_errors)
            )
        parts.append("Conversation History to Summarize:\n" + transcript)
        return "\n\n".join(parts)


__all__ = [
    "HistorySummarizer",
    "SummarizeCallable",
    "SummaryResult",
    "extractive_summarize",
    "render_transcript",
]
