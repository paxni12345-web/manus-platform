"""Cache-friendly prompt ordering (system -> tools -> notes/plan -> history).

Callers: agent_core context_builder and ContextManager.
Constraints: Keeps prefix deterministic across steps to maximize Anthropic prompt cache.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMRole,
    TextBlock,
)
from packages.contracts.plan import Plan
from packages.contracts.tool import ToolSpec


@dataclass(frozen=True, slots=True)
class PromptLayoutResult:
    """Assembled LLMRequest plus deterministic prefix digest for cache checks."""

    request: LLMRequest
    prefix_digest: str
    prefix_message_count: int


def format_plan_section(plan: Plan) -> str:
    """Render structured Plan items deterministically for stable prompt prefixes."""
    if not plan.items:
        return ""
    lines = ["## Active Plan"]
    for item in plan.items:
        lines.append(f"- [{item.status.value}] {item.id}: {item.text}")
    return "\n".join(lines)


def format_prefix_context(
    *,
    plan: Plan | None = None,
    notes: Sequence[str] = (),
    compacted_summary: str | None = None,
) -> str:
    """Render deterministic semi-static context prefix text prior to chat history."""
    sections: list[str] = []
    if plan is not None:
        rendered_plan = format_plan_section(plan)
        if rendered_plan:
            sections.append(rendered_plan)

    clean_notes = [note.strip() for note in notes if note and note.strip()]
    if clean_notes:
        sections.append("## Workspace Notes\n" + "\n\n".join(clean_notes))

    if compacted_summary and compacted_summary.strip():
        sections.append("## Earlier Context Summary\n" + compacted_summary.strip())

    return "\n\n".join(sections)


def _compute_prefix_digest(
    *,
    system: str,
    tools: Sequence[ToolSpec],
    prefix_messages: Sequence[LLMMessage],
) -> str:
    hasher = hashlib.sha256()
    hasher.update(system.encode("utf-8"))
    for spec in tools:
        payload = json.dumps(
            {
                "name": spec.name,
                "description": spec.description,
                "json_schema": spec.json_schema,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        hasher.update(payload.encode("utf-8"))
    for msg in prefix_messages:
        hasher.update(msg.model_dump_json().encode("utf-8"))
    return hasher.hexdigest()


def build_prompt_layout(
    *,
    model: str,
    system_prompt: str,
    tools: Sequence[ToolSpec] = (),
    plan: Plan | None = None,
    notes: Sequence[str] = (),
    compacted_summary: str | None = None,
    history: Sequence[LLMMessage] = (),
    max_tokens: int = 4096,
    temperature: float = 0.0,
    sort_tools: bool = True,
) -> PromptLayoutResult:
    """Assemble an LLMRequest ordered system -> tools -> notes/plan -> history."""
    ordered_tools = (
        sorted(tools, key=lambda spec: spec.name) if sort_tools else list(tools)
    )
    prefix_text = format_prefix_context(
        plan=plan, notes=notes, compacted_summary=compacted_summary
    )

    prefix_messages: list[LLMMessage] = []
    if prefix_text:
        prefix_messages.append(
            LLMMessage(role=LLMRole.user, content=[TextBlock(text=prefix_text)])
        )

    all_messages = [*prefix_messages, *history]
    breakpoints = [len(prefix_messages) - 1] if prefix_messages else []

    request = LLMRequest(
        model=model,
        system=system_prompt.strip(),
        messages=all_messages,
        tools=ordered_tools,
        max_tokens=max_tokens,
        temperature=temperature,
        cache_breakpoints=breakpoints,
    )
    digest = _compute_prefix_digest(
        system=request.system,
        tools=ordered_tools,
        prefix_messages=prefix_messages,
    )
    return PromptLayoutResult(
        request=request,
        prefix_digest=digest,
        prefix_message_count=len(prefix_messages),
    )


__all__ = [
    "PromptLayoutResult",
    "build_prompt_layout",
    "format_plan_section",
    "format_prefix_context",
]
