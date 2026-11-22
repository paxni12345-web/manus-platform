"""Tool execution pipeline with timeout, error mapping, audit, events, and offload.

Callers: Agent loop step_runner / tool_dispatcher and integration/unit tests.
Constraints: Never leaks unhandled exceptions (except CancelledError); scrubs secrets.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from contextvars import Token
from typing import Any

from packages import observability as obs
from packages.config.limits import DEFAULT_TOOL_TIMEOUT_SECONDS, MAX_TOOL_OUTPUT_BYTES
from packages.contracts.common import JsonDict, StepId, TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import (
    ToolCall,
    ToolResultPayload,
    truncate_output_preview,
)
from packages.contracts.tool import (
    AuditSink,
    EventEmitterPort,
    RiskLevel,
    ToolError,
    ToolResult,
)
from packages.security.audit import record_audit_event, should_audit_risk
from packages.security.secret_scrubber import SecretScrubber
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import PolicyDenied, ToolExecutionError, ToolTimeout
from packages.tools.output_truncation import truncate_tool_output
from packages.tools.registry import ToolNotFoundError, ToolRegistry
from packages.tools.result_store import ToolResultStore

logger = obs.get_logger(__name__)


def _serialize_preview(output: str | JsonDict) -> str:
    if isinstance(output, str):
        return output
    return json.dumps(output, ensure_ascii=False, default=str)


def _bind_tokens(ctx: ToolContext) -> list[tuple[Any, Token[str | None]]]:
    tokens: list[tuple[Any, Token[str | None]]] = [
        (obs.task_id_var, obs.set_task_id(str(ctx.task_id))),
        (obs.step_id_var, obs.set_step_id(str(ctx.step_id))),
    ]
    if ctx.user_id is not None:
        tokens.append((obs.user_id_var, obs.set_user_id(str(ctx.user_id))))
    return tokens


def _map_exception_to_error(
    exc: Exception, *, tool_name: str, timeout_s: float, scrubber: SecretScrubber
) -> ToolError:
    if isinstance(exc, (TimeoutError, ToolTimeout)):
        return ToolTimeout(
            f"Tool {tool_name!r} timed out after {timeout_s:g}s",
            tool_name=tool_name,
            timeout_s=timeout_s,
            hint="Narrow scope, inspect long-running work, or retry.",
        ).to_tool_error()
    if isinstance(exc, ToolExecutionError):
        return exc.to_tool_error()
    if isinstance(exc, AppError):
        return ToolError(
            code=exc.code,
            message=scrubber.scrub_text(exc.message),
            hint=exc.hint,
            retryable=exc.retryable,
        )
    scrubbed = scrubber.scrub_text(str(exc) or type(exc).__name__)
    logger.warning("Unhandled exception in tool %s: %s", tool_name, scrubbed)
    return ToolError(
        code=ErrorCode.INTERNAL_ERROR,
        message=f"Tool {tool_name!r} execution failed: {scrubbed}",
        hint="Inspect tool arguments or sandbox state before retrying.",
        retryable=False,
    )


class ToolExecutor:
    """Orchestrates validated tool calls with timeout, audit, events, and offload."""

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        result_store: ToolResultStore | None = None,
        event_emitter: EventEmitterPort | None = None,
        audit_sink: AuditSink | None = None,
        scrubber: SecretScrubber | None = None,
        default_timeout_s: int = DEFAULT_TOOL_TIMEOUT_SECONDS,
        max_output_bytes: int = MAX_TOOL_OUTPUT_BYTES,
    ) -> None:
        self._registry = registry
        self._result_store = result_store
        self._event_emitter = event_emitter
        self._audit_sink = audit_sink
        self._scrubber = scrubber or SecretScrubber()
        self._default_timeout_s = max(1, default_timeout_s)
        self._max_output_bytes = max(256, max_output_bytes)

    def _scrub_output(self, output: str | JsonDict) -> str | JsonDict:
        scrubbed = self._scrubber.scrub_value(output)
        return scrubbed if isinstance(scrubbed, (str, dict)) else str(scrubbed)

    async def _emit(
        self, ctx: ToolContext, event_type: EventType, payload: JsonDict
    ) -> None:
        emitter = ctx.event_emitter or self._event_emitter
        if emitter is None:
            return
        try:
            await emitter.emit(TaskId(str(ctx.task_id)), event_type, payload)
        except Exception as exc:
            logger.warning("Failed emitting %s event: %s", event_type.value, exc)

    async def _audit_if_needed(
        self, tool: Tool, ctx: ToolContext, args_preview: JsonDict
    ) -> None:
        risk = tool.spec().risk
        sink = ctx.audit_sink or self._audit_sink
        if sink is None or (
            not should_audit_risk(risk) and not tool.spec().connector_id
        ):
            return
        meta: JsonDict = {
            "tool": tool.name,
            "risk": risk.value,
            "step_id": str(ctx.step_id),
            "args": args_preview,
        }
        try:
            await record_audit_event(
                sink,
                actor=str(ctx.user_id or ctx.task_id),
                action=f"tool.{tool.name}",
                target=f"task:{ctx.task_id}:step:{ctx.step_id}",
                meta=meta,
                scrubber=self._scrubber,
            )
        except Exception as exc:
            logger.warning("Audit sink failed for tool %s: %s", tool.name, exc)

    async def _finalize(
        self, tool_name: str, ctx: ToolContext, raw_result: ToolResult
    ) -> ToolResult:
        scrubbed_out = self._scrub_output(raw_result.output)
        trunc = await truncate_tool_output(
            scrubbed_out, ctx=ctx, tool_name=tool_name, max_bytes=self._max_output_bytes
        )
        err = raw_result.error
        if err is not None:
            err = err.model_copy(
                update={"message": self._scrubber.scrub_text(err.message)}
            )
        final = raw_result.model_copy(update={"output": trunc.content, "error": err})
        store = self._result_store
        if store is None and ctx.result_store is not None:
            store = ToolResultStore(object_store=ctx.result_store, sandbox=ctx.sandbox)
        if store is not None:
            try:
                await store.save(
                    task_id=ctx.task_id,
                    step_id=ctx.step_id,
                    tool_name=tool_name,
                    result=final,
                    full_output=scrubbed_out,
                    truncated=trunc.was_truncated,
                    offload_path=trunc.offload_path,
                )
            except Exception as exc:
                logger.warning("Failed persisting result for %s: %s", tool_name, exc)

        payload = ToolResultPayload(
            step_id=StepId(str(ctx.step_id)),
            ok=final.ok,
            output_preview=truncate_output_preview(_serialize_preview(final.output)),
            artifacts=final.artifacts,
            error=final.error,
        ).model_dump(mode="json")
        await self._emit(ctx, EventType.tool_result, payload)
        return final

    async def execute(
        self,
        tool_name: str,
        raw_args: Mapping[str, Any],
        ctx: ToolContext,
        *,
        timeout_s: float | None = None,
    ) -> ToolResult:
        """Validate, audit, run with timeout, truncate/store output, and emit events."""
        tokens = _bind_tokens(ctx)
        scrubbed = self._scrubber.scrub_value(dict(raw_args))
        args_preview: JsonDict = dict(scrubbed) if isinstance(scrubbed, dict) else {}
        step_id = StepId(str(ctx.step_id))
        span_attrs = {"tool.name": tool_name, "tool.step_id": str(ctx.step_id)}

        try:
            with obs.start_span(f"tool.{tool_name}", attributes=span_attrs) as span:
                call_payload = ToolCall(
                    step_id=step_id, tool=tool_name, args_preview=args_preview
                ).model_dump(mode="json")
                await self._emit(ctx, EventType.tool_call, call_payload)

                tool = self._registry.find(tool_name)
                if tool is None:
                    raw_result = ToolResult(
                        ok=False, error=ToolNotFoundError(tool_name).to_tool_error()
                    )
                else:
                    spec = tool.spec()
                    fallback_t = spec.timeout_s or self._default_timeout_s
                    eff_timeout = float(fallback_t if timeout_s is None else timeout_s)
                    span.set_attribute("tool.risk", RiskLevel(spec.risk).value)
                    try:
                        pol = ctx.extra.get("org_policy")
                        if isinstance(pol, Mapping) and tool_name in (
                            pol.get("denied_tools") or ()
                        ):
                            raise PolicyDenied(
                                f"Tool {tool_name!r} denied by OrgPolicy"
                            )
                        validated = tool.validate_args(raw_args)
                        await self._audit_if_needed(tool, ctx, args_preview)
                        raw_result = await asyncio.wait_for(
                            tool.run(validated, ctx), timeout=eff_timeout
                        )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        span.record_exception(exc)
                        mapped = _map_exception_to_error(
                            exc,
                            tool_name=tool_name,
                            timeout_s=eff_timeout,
                            scrubber=self._scrubber,
                        )
                        raw_result = ToolResult(ok=False, error=mapped)

                if not raw_result.ok and raw_result.error is not None:
                    span.set_status("error", raw_result.error.message)
                return await self._finalize(tool_name, ctx, raw_result)
        finally:
            for var, tok in reversed(tokens):
                var.reset(tok)


__all__ = ["ToolExecutor"]
