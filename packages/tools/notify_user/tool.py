"""Non-blocking progress notification tool with 1/minute rate-limit coalescing.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Emits progress event without pausing; coalesces calls within 60s.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final, Protocol, runtime_checkable

from packages import observability as obs
from packages.contracts.events.base import EventType
from packages.contracts.events.interaction import UserMessage
from packages.contracts.tool import ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.notify_user.schema import TOOL_SPEC, NotifyUserArgs

logger = obs.get_logger(__name__)

NOTIFY_RATE_LIMIT_SECONDS: Final[float] = 60.0


@runtime_checkable
class NotificationSinkPort(Protocol):
    """Optional external notification sink port (e.g. web push / email / webhook)."""

    async def notify(self, task_id: str, message: str, attachments: list[str]) -> None:
        """Deliver a progress notification to external user channels."""


@dataclass
class _TaskNotifyBucket:
    last_sent_at: float | None = None
    buffered_messages: list[str] = field(default_factory=list)
    buffered_attachments: list[str] = field(default_factory=list)


class NotifyUserTool(Tool):
    """Deliver non-blocking progress updates to the user at <= 1 emit per minute."""

    args_model = NotifyUserArgs
    args_schema = NotifyUserArgs

    def __init__(
        self,
        *,
        rate_limit_seconds: float = NOTIFY_RATE_LIMIT_SECONDS,
        clock: Callable[[], float] | None = None,
        sink: NotificationSinkPort | None = None,
    ) -> None:
        self._window_s = max(0.0, float(rate_limit_seconds))
        self._clock = clock
        self._sink = sink
        self._buckets: dict[str, _TaskNotifyBucket] = {}

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for notify_user."""
        return TOOL_SPEC

    def _now(self) -> float:
        return time.monotonic() if self._clock is None else float(self._clock())

    async def _deliver(
        self, ctx: ToolContext, message: str, attachments: list[str]
    ) -> None:
        if ctx.event_emitter is not None:
            payload = UserMessage(content=message).model_dump(mode="json")
            payload["attachments"] = list(attachments)
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.user_message, payload
                )
            except Exception as exc:
                logger.warning("Failed emitting user_message progress event: %s", exc)

        sink = self._sink or ctx.extra.get("notification_sink")
        if isinstance(sink, NotificationSinkPort):
            await sink.notify(str(ctx.task_id), message, list(attachments))

    async def run(self, args: NotifyUserArgs, ctx: ToolContext) -> ToolResult:
        """Send progress update immediately or coalesce if within 60s window."""
        parsed = args if isinstance(args, NotifyUserArgs) else self.validate_args(args)
        task_key = str(ctx.task_id)
        now = self._now()
        bucket = self._buckets.setdefault(task_key, _TaskNotifyBucket())

        bucket.buffered_messages.append(parsed.message.strip())
        for path in parsed.attachments:
            if path not in bucket.buffered_attachments:
                bucket.buffered_attachments.append(path)

        if (
            bucket.last_sent_at is not None
            and (now - bucket.last_sent_at) < self._window_s
        ):
            combined_preview = "\n".join(bucket.buffered_messages)
            return ToolResult(
                ok=True,
                output={
                    "delivered": False,
                    "coalesced": True,
                    "buffered_count": len(bucket.buffered_messages),
                    "message": combined_preview,
                    "attachments": list(bucket.buffered_attachments),
                },
            )

        merged_message = "\n".join(bucket.buffered_messages)
        merged_attachments = list(bucket.buffered_attachments)
        merged_count = len(bucket.buffered_messages)
        bucket.buffered_messages.clear()
        bucket.buffered_attachments.clear()
        bucket.last_sent_at = now

        await self._deliver(ctx, merged_message, merged_attachments)
        return ToolResult(
            ok=True,
            output={
                "delivered": True,
                "coalesced": merged_count > 1,
                "merged_count": merged_count,
                "message": merged_message,
                "attachments": merged_attachments,
            },
        )


TOOL = NotifyUserTool()


def build_tool() -> NotifyUserTool:
    """Instantiate default NotifyUserTool for catalog discovery."""
    return NotifyUserTool()


__all__ = [
    "NOTIFY_RATE_LIMIT_SECONDS",
    "TOOL",
    "NotificationSinkPort",
    "NotifyUserTool",
    "build_tool",
]
