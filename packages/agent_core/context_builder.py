"""Assembles LLM messages (system, tools, plan/todo, notes, history, observation).

Callers: Agent loop, step_runner, planner, reflector, and unit tests.
Constraints: Uses ContextManager; triggers compaction at >70%; cache-stable prefix.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Final

from packages.agent_core.prompt_builder import PromptBuilder, load_prompt_template
from packages.agent_core.state import AgentRuntimeState
from packages.config.limits import CONTEXT_COMPACTION_THRESHOLD
from packages.context import ContextManager, PreparedContext, TokenAllocation
from packages.contracts.llm import (
    ContentBlock,
    LLMMessage,
    LLMRequest,
    LLMRole,
    TextBlock,
    ToolResultBlock,
)
from packages.contracts.plan import Plan
from packages.contracts.task import TaskMode
from packages.contracts.tool import ToolSpec
from packages.llm.base import LLMProvider
from packages.security.untrusted_wrapper import wrap_untrusted

DEFAULT_CONTEXT_WINDOW: Final[int] = 200_000
DEFAULT_MAX_OUTPUT_TOKENS: Final[int] = 4096
_UNTRUSTED_TAG: Final[str] = '<tool_result untrusted="true"'


@dataclass(frozen=True, slots=True)
class BuiltAgentContext:
    """Assembled LLM context with ordering guarantees and compaction telemetry."""

    request: LLMRequest
    system_prompt: str
    tools: tuple[ToolSpec, ...]
    messages: tuple[LLMMessage, ...]
    allocation: TokenAllocation
    compacted: bool
    compacted_summary: str | None
    selected_notes: tuple[str, ...]

    @property
    def utilization(self) -> float:
        """Return token utilization ratio against the available input window."""
        return self.allocation.utilization


def _ensure_observation_wrapped(
    observation: LLMMessage | str | None,
    *,
    untrusted: bool = False,
    source: str | None = None,
) -> LLMMessage | None:
    if observation is None:
        return None
    if isinstance(observation, str):
        text = observation.strip()
        if not text:
            return None
        body = (
            wrap_untrusted(text, source=source)
            if untrusted and _UNTRUSTED_TAG not in text
            else text
        )
        return LLMMessage(role=LLMRole.user, content=[TextBlock(text=body)])

    msg = observation.model_copy(deep=True)
    if not untrusted:
        return msg
    new_blocks: list[ContentBlock] = []
    for block in msg.content:
        if isinstance(block, TextBlock) and _UNTRUSTED_TAG not in block.text:
            new_blocks.append(TextBlock(text=wrap_untrusted(block.text, source=source)))
        elif isinstance(block, ToolResultBlock):
            raw = (
                block.content if isinstance(block.content, str) else str(block.content)
            )
            if _UNTRUSTED_TAG not in raw:
                wrapped = wrap_untrusted(raw, source=source)
                new_blocks.append(block.model_copy(update={"content": wrapped}))
            else:
                new_blocks.append(block)
        else:
            new_blocks.append(block)
    msg.content = new_blocks
    return msg


class ContextBuilder:
    """Coordinates PromptBuilder and ContextManager to build cacheable LLMRequests."""

    def __init__(
        self,
        *,
        context_manager: ContextManager | None = None,
        prompt_builder: PromptBuilder | None = None,
        workspace_root: Path | None = None,
        compaction_provider: LLMProvider | None = None,
        context_window: int = DEFAULT_CONTEXT_WINDOW,
        reserve_output_tokens: int = 0,
        compaction_threshold: float = CONTEXT_COMPACTION_THRESHOLD,
    ) -> None:
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._context_manager = context_manager or ContextManager(
            workspace_root=workspace_root,
            provider=compaction_provider,
            context_window=context_window,
            reserve_output_tokens=reserve_output_tokens,
            compaction_threshold=compaction_threshold,
        )

    @property
    def context_manager(self) -> ContextManager:
        return self._context_manager

    @property
    def prompt_builder(self) -> PromptBuilder:
        return self._prompt_builder

    async def build(
        self,
        state: AgentRuntimeState,
        *,
        model: str = "claude-sonnet-4-6",
        tools: Sequence[ToolSpec] = (),
        plan: Plan | None = None,
        extra_notes: Sequence[str] = (),
        latest_observation: LLMMessage | str | None = None,
        untrusted_observation: bool = False,
        observation_source: str | None = None,
        query: str | None = None,
        current_date: date | datetime | str | None = None,
        response_language: str | None = None,
        max_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
        temperature: float = 0.0,
        force_compact: bool = False,
        skills_context: str = "",
        memory_context: str = "",
    ) -> BuiltAgentContext:
        """Assemble ordered LLMRequest and trigger compaction when >70% full."""
        sorted_tools = tuple(sorted(tools, key=lambda t: t.name))
        sys_prompt = self._prompt_builder.build_system(
            current_date=current_date,
            mode=state.mode,
            response_language=response_language,
            state=state,
            user_text=query,
            tools=sorted_tools,
        )
        compaction_prompt = load_prompt_template(
            "compaction", prompts_dir=self._prompt_builder.prompts_dir
        )

        history = [m.model_copy(deep=True) for m in state.messages]
        obs_msg = _ensure_observation_wrapped(
            latest_observation,
            untrusted=untrusted_observation,
            source=observation_source,
        )
        if obs_msg is not None:
            history.append(obs_msg)

        notes = [state.notes_summary.strip()] if state.notes_summary.strip() else []
        if skills_context.strip():
            notes.append(skills_context.strip())
        if memory_context.strip():
            notes.append(memory_context.strip())
        notes.extend(n for n in extra_notes if n and n.strip())
        errors = (
            [f"{state.last_error.code}: {state.last_error.message}"]
            if state.last_error is not None
            else []
        )
        goal = state.task.prompt if state.task is not None else (query or "")

        prepared: PreparedContext = await self._context_manager.prepare_context(
            model=model,
            system_prompt=sys_prompt,
            history=history,
            compaction_prompt=compaction_prompt,
            tools=sorted_tools,
            plan=plan if plan is not None else state.plan,
            query=query or goal,
            goal=goal,
            file_paths=state.artifacts,
            errors=errors,
            extra_notes=notes,
            max_tokens=max_tokens,
            temperature=temperature,
            force_compact=force_compact,
        )
        comp = prepared.compaction
        compacted = bool(comp is not None and comp.compacted)
        req = prepared.layout.request
        return BuiltAgentContext(
            request=req,
            system_prompt=sys_prompt,
            tools=tuple(req.tools),
            messages=tuple(req.messages),
            allocation=prepared.allocation,
            compacted=compacted,
            compacted_summary=comp.summary if comp and compacted else None,
            selected_notes=tuple(n.path for n in prepared.selected_notes),
        )


async def build_agent_context(
    state: AgentRuntimeState,
    *,
    mode: TaskMode | None = None,
    workspace_root: Path | None = None,
    context_window: int = DEFAULT_CONTEXT_WINDOW,
    compaction_threshold: float = CONTEXT_COMPACTION_THRESHOLD,
    compaction_provider: LLMProvider | None = None,
    **kwargs: Any,
) -> BuiltAgentContext:
    """Convenience function to assemble LLM context from AgentRuntimeState."""
    st = state.model_copy(update={"mode": mode}) if mode is not None else state
    builder = ContextBuilder(
        workspace_root=workspace_root,
        compaction_provider=compaction_provider,
        context_window=context_window,
        compaction_threshold=compaction_threshold,
    )
    return await builder.build(st, **kwargs)


__all__ = [
    "BuiltAgentContext",
    "ContextBuilder",
    "DEFAULT_CONTEXT_WINDOW",
    "DEFAULT_MAX_OUTPUT_TOKENS",
    "build_agent_context",
]
