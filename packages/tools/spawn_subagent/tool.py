"""Subagent delegation tool enforcing depth <= 2, concurrency <= 4, and summary cap.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Calls injected SubagentPort only; never imports packages.agent_core.
"""

from __future__ import annotations

import asyncio
from typing import Final

from packages import observability as obs
from packages.contracts.errors import ErrorCode
from packages.contracts.events.agent import SubagentFinished, SubagentStarted
from packages.contracts.events.base import EventType
from packages.contracts.tool import SubagentPort, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.spawn_subagent.schema import TOOL_SPEC, SpawnSubagentArgs

logger = obs.get_logger(__name__)

MAX_SUBAGENT_DEPTH: Final[int] = 2
MAX_CONCURRENT_SUBAGENTS: Final[int] = 4
MAX_SUBAGENT_SUMMARY_CHARS: Final[int] = 4_000


def _clip_summary(summary: str, max_chars: int) -> str:
    text = summary.strip()
    if len(text) <= max_chars:
        return text
    suffix = " ... [truncated]"
    budget = max(1, max_chars - len(suffix))
    return text[:budget].rstrip() + suffix


class SpawnSubagentTool(Tool):
    """Delegate a bounded subtask through SubagentPort with depth and parallel caps."""

    args_model = SpawnSubagentArgs
    args_schema = SpawnSubagentArgs

    def __init__(
        self,
        *,
        subagent_port: SubagentPort | None = None,
        max_depth: int = MAX_SUBAGENT_DEPTH,
        max_concurrent: int = MAX_CONCURRENT_SUBAGENTS,
        max_summary_chars: int = MAX_SUBAGENT_SUMMARY_CHARS,
    ) -> None:
        self._subagent_port = subagent_port
        self._max_depth = max(1, int(max_depth))
        self._max_concurrent = max(1, int(max_concurrent))
        self._max_summary_chars = max(128, int(max_summary_chars))
        self._semaphores: dict[str, asyncio.Semaphore] = {}

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for spawn_subagent."""
        return TOOL_SPEC

    async def run(self, args: SpawnSubagentArgs, ctx: ToolContext) -> ToolResult:
        """Enforce depth <= 2 and concurrency <= 4, call port, return summary+paths."""
        parsed = (
            args if isinstance(args, SpawnSubagentArgs) else self.validate_args(args)
        )
        raw_depth = ctx.extra.get("subagent_depth", 0)
        current_depth = int(raw_depth) if isinstance(raw_depth, (int, str)) else 0
        next_depth = current_depth + 1

        if next_depth > self._max_depth:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.TOOL_POLICY_DENIED,
                    message=(
                        f"Subagent nesting depth {next_depth} exceeds maximum "
                        f"allowed depth ({self._max_depth})."
                    ),
                    hint="Complete remaining work directly without deeper delegation.",
                    retryable=False,
                ),
            )

        active_count = ctx.extra.get("active_subagents", 0)
        if isinstance(active_count, int) and active_count >= self._max_concurrent:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.QUOTA_CONCURRENT_LIMIT,
                    message=(
                        f"Maximum concurrent subagents ({self._max_concurrent}) "
                        "already running for this task."
                    ),
                    hint="Await running subagents before spawning more.",
                    retryable=True,
                ),
            )

        port = self._subagent_port or ctx.subagent_port
        if port is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.SANDBOX_UNAVAILABLE,
                    message="SubagentPort is not bound on ToolContext.",
                    hint="Inject SubagentPort on ToolContext before spawn_subagent.",
                    retryable=False,
                ),
            )

        task_key = str(ctx.task_id)
        sem = self._semaphores.setdefault(
            task_key, asyncio.Semaphore(self._max_concurrent)
        )
        sub_id_hint = f"sub-{ctx.step_id}"

        async with sem:
            if ctx.event_emitter is not None:
                started_payload = SubagentStarted(
                    subagent_id=sub_id_hint,
                    role=parsed.role,
                    instruction=parsed.instruction[:500],
                ).model_dump(mode="json")
                try:
                    await ctx.event_emitter.emit(
                        ctx.resolved_task_id,
                        EventType.subagent_started,
                        started_payload,
                    )
                except Exception as exc:
                    logger.warning("Failed emitting subagent_started: %s", exc)

            outcome = await port.spawn(
                parsed.role,
                parsed.instruction,
                parsed.tools,
                parsed.max_steps,
            )

            bounded_summary = _clip_summary(outcome.summary, self._max_summary_chars)
            resolved_id = outcome.subagent_id or sub_id_hint
            if ctx.event_emitter is not None:
                finished_payload = SubagentFinished(
                    subagent_id=resolved_id,
                    role=outcome.role,
                    summary=bounded_summary,
                    ok=outcome.ok,
                ).model_dump(mode="json")
                try:
                    await ctx.event_emitter.emit(
                        ctx.resolved_task_id,
                        EventType.subagent_finished,
                        finished_payload,
                    )
                except Exception as exc:
                    logger.warning("Failed emitting subagent_finished: %s", exc)

        artifact_paths = [ref.path for ref in outcome.artifacts]
        if not outcome.ok:
            return ToolResult(
                ok=False,
                output={
                    "subagent_id": resolved_id,
                    "role": outcome.role,
                    "summary": bounded_summary,
                    "paths": artifact_paths,
                },
                artifacts=list(outcome.artifacts),
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=bounded_summary or f"Subagent {outcome.role!r} failed.",
                    retryable=True,
                ),
            )

        return ToolResult(
            ok=True,
            output={
                "subagent_id": resolved_id,
                "role": outcome.role,
                "summary": bounded_summary,
                "paths": artifact_paths,
            },
            artifacts=list(outcome.artifacts),
        )


TOOL = SpawnSubagentTool()


def build_tool() -> SpawnSubagentTool:
    """Instantiate default SpawnSubagentTool for catalog discovery."""
    return SpawnSubagentTool()


__all__ = [
    "MAX_CONCURRENT_SUBAGENTS",
    "MAX_SUBAGENT_DEPTH",
    "MAX_SUBAGENT_SUMMARY_CHARS",
    "TOOL",
    "SpawnSubagentTool",
    "build_tool",
]
