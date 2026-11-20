"""Interactive ask_user tool emitting AskUser event, setting waiting_user, and pausing.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Pauses via PauseSignal; resumes on answer; cancels politely after 24h.
"""

from __future__ import annotations

from typing import Final

from packages import observability as obs
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.interaction import AskUser
from packages.contracts.events.lifecycle import TaskCancelled
from packages.contracts.task import TaskStatus
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.ask_user.schema import TOOL_SPEC, AskUserArgs
from packages.tools.base import Tool, ToolContext

logger = obs.get_logger(__name__)

ASK_USER_MAX_WAIT_SECONDS: Final[int] = 24 * 3600


class AskUserTool(Tool):
    """Pause task execution to ask the user a clarifying question and await reply."""

    args_model = AskUserArgs
    args_schema = AskUserArgs

    def __init__(self, *, max_wait_seconds: int = ASK_USER_MAX_WAIT_SECONDS) -> None:
        self._max_wait_seconds = max(60, int(max_wait_seconds))

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for ask_user."""
        return TOOL_SPEC

    async def run(self, args: AskUserArgs, ctx: ToolContext) -> ToolResult:
        """Emit ask_user, mark waiting_user, return PauseSignal, or resume/timeout."""
        parsed = args if isinstance(args, AskUserArgs) else self.validate_args(args)

        waited_s = float(ctx.extra.get("waited_seconds", 0.0) or 0.0)
        if waited_s >= self._max_wait_seconds or bool(
            ctx.extra.get("ask_user_expired")
        ):
            ctx.extra["task_status"] = TaskStatus.cancelled.value
            polite_msg = (
                "No response was received within 24 hours, so this task has been "
                "politely cancelled. Feel free to start a new task or reply anytime."
            )
            if ctx.event_emitter is not None:
                cancel_payload = TaskCancelled(reason=polite_msg).model_dump(
                    mode="json"
                )
                try:
                    await ctx.event_emitter.emit(
                        ctx.resolved_task_id, EventType.task_cancelled, cancel_payload
                    )
                except Exception as exc:
                    logger.warning("Failed emitting task_cancelled event: %s", exc)
            return ToolResult(
                ok=False,
                output={
                    "status": TaskStatus.cancelled.value,
                    "question": parsed.question,
                    "message": polite_msg,
                },
                error=ToolError(
                    code=ErrorCode.TOOL_TIMEOUT,
                    message=polite_msg,
                    hint="Reply to resume or submit a new task when ready.",
                    retryable=False,
                ),
            )

        user_reply = ctx.extra.get("user_reply")
        if isinstance(user_reply, str) and user_reply.strip():
            ctx.extra["task_status"] = TaskStatus.running.value
            return ToolResult(
                ok=True,
                output={
                    "status": TaskStatus.running.value,
                    "question": parsed.question,
                    "answer": user_reply.strip(),
                    "resumed": True,
                },
            )

        ctx.extra["task_status"] = TaskStatus.waiting_user.value
        event_model = AskUser(
            question=parsed.question,
            options=list(parsed.options),
            allow_free_text=parsed.allow_free_text,
        )
        if ctx.event_emitter is not None:
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id,
                    EventType.ask_user,
                    event_model.model_dump(mode="json"),
                )
            except Exception as exc:
                logger.warning("Failed emitting ask_user event: %s", exc)

        signal = PauseSignal(
            reason="ask_user",
            question=parsed.question,
            options=list(parsed.options),
            allow_free_text=parsed.allow_free_text,
        )
        return ToolResult(
            ok=True,
            output={
                "status": TaskStatus.waiting_user.value,
                "question": parsed.question,
                "options": list(parsed.options),
                "allow_free_text": parsed.allow_free_text,
            },
            pause_signal=signal,
        )


TOOL = AskUserTool()


def build_tool() -> AskUserTool:
    """Instantiate default AskUserTool for catalog discovery."""
    return AskUserTool()


__all__ = ["ASK_USER_MAX_WAIT_SECONDS", "TOOL", "AskUserTool", "build_tool"]
