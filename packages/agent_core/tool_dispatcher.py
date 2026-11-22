"""Dispatches LLM ToolUseBlocks with risk/approval gates and untrusted wrapping.
Callers: Agent loop, step_runner, and unit tests.
Constraints: Unknown tool -> informative LLM error; approval gate -> waiting_user.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from datetime import timedelta
from enum import StrEnum
from typing import Any, Final

from pydantic import BaseModel, ConfigDict

from packages.agent_core.state import AgentRuntimeState, PendingApproval
from packages.contracts.checkpoint import PendingAsk
from packages.contracts.common import ApprovalId, new_approval_id, utc_now
from packages.contracts.events.base import EventType
from packages.contracts.events.interaction import ApprovalRequested
from packages.contracts.llm import LLMMessage, LLMRole, ToolResultBlock, ToolUseBlock
from packages.contracts.task import TaskStatus
from packages.contracts.tool import EventEmitterPort, RiskLevel, ToolResult
from packages.security import approval_policy as _ap
from packages.security.risk_classifier import classify_action_risk
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.executor import ToolExecutor
from packages.tools.registry import ToolRegistry

UNTRUSTED_TOOL_NAMES: Final[frozenset[str]] = frozenset(
    "web_search web_fetch browser_navigate browser_view browser_click "
    "browser_type browser_scroll browser_press_key browser_console".split()
)
_UNTRUSTED_MARKER: Final[str] = '<tool_result untrusted="true"'


class DispatchStatus(StrEnum):
    """Outcome status for a single dispatched ToolUseBlock."""

    executed = "executed"
    awaiting_approval = "awaiting_approval"
    unknown_tool = "unknown_tool"
    denied = "denied"


class ToolDispatchOutcome(BaseModel):
    """Result of dispatching a single ToolUseBlock."""

    model_config = ConfigDict(frozen=True)

    tool_use_id: str
    tool_name: str
    status: DispatchStatus
    block: ToolResultBlock
    tool_result: ToolResult | None = None
    risk: RiskLevel = RiskLevel.low
    untrusted: bool = False
    approval_id: ApprovalId | None = None


class BatchDispatchOutcome(BaseModel):
    """Aggregated result of dispatching one or more ToolUseBlocks in a turn."""

    model_config = ConfigDict(frozen=True)

    items: tuple[ToolDispatchOutcome, ...]
    halted_for_approval: bool = False
    pending_approval_ids: tuple[ApprovalId, ...] = ()
    executed_in_parallel: bool = False

    @property
    def blocks(self) -> tuple[ToolResultBlock, ...]:
        """Return ordered ToolResultBlocks ready to append as a user message."""
        return tuple(item.block for item in self.items)

    def to_message(self) -> LLMMessage:
        """Build an LLMMessage containing all ToolResultBlocks."""
        return LLMMessage(role=LLMRole.user, content=list(self.blocks))


def _out(
    call: ToolUseBlock,
    status: DispatchStatus,
    content: str,
    is_error: bool = False,
    **extra: Any,
) -> ToolDispatchOutcome:
    blk = ToolResultBlock(tool_use_id=call.id, content=content, is_error=is_error)
    d: dict[str, Any] = {"tool_use_id": call.id, "tool_name": call.name}
    d.update(status=status, block=blk, **extra)
    return ToolDispatchOutcome.model_validate(d)


def _format_tool_output(
    name: str, res: ToolResult, untrusted: bool
) -> tuple[str, bool]:
    out = res.output
    raw = out if isinstance(out, str) else ""
    if not isinstance(out, str) and out is not None:
        raw = json.dumps(out, ensure_ascii=False)
    text = raw
    if not res.ok:
        e = res.error
        code = e.code.value if e is not None else "TOOL_ERROR"
        msg = e.message if e is not None else (raw or "Tool execution failed")
        hint = f" (Hint: {e.hint})" if e is not None and e.hint else ""
        text = f"Error [{code}]: {msg}{hint}"
    wrap = bool(getattr(res, "untrusted", False) or untrusted)
    if wrap and text and _UNTRUSTED_MARKER not in text:
        text = wrap_untrusted(text, source=name)
    return text, wrap


class ToolDispatcher:
    """Routes ToolUseBlocks to ToolExecutor with risk checks and approval gating."""

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        executor: ToolExecutor | None = None,
        approval_settings: _ap.ApprovalSettings | None = None,
        emitter: EventEmitterPort | None = None,
        approval_ttl_seconds: int = 900,
        policy_engine: Any = None,
    ) -> None:
        self._registry, self._executor = registry, executor or ToolExecutor(registry)
        self._approval_settings, self._emitter = approval_settings, emitter
        self._approval_ttl_s = max(60, approval_ttl_seconds)
        self._policy_engine = policy_engine

    @property
    def registry(self) -> ToolRegistry:
        """Return underlying ToolRegistry."""
        return self._registry

    def _check_needs_approval(
        self, tool: Tool, call: ToolUseBlock, ctx: ToolContext
    ) -> tuple[bool, RiskLevel, str]:
        ass = classify_action_risk(call.name, call.input, declared_risk=tool.risk)
        force = bool(getattr(tool, "requires_approval", False))
        ap = self._approval_settings
        dec = _ap.evaluate_approval_policy(
            ass.risk, mode=ctx.mode, user_settings=ap, force_approval=force
        )
        return dec.requires_approval, ass.risk, dec.reason

    async def dispatch_one(
        self,
        call: ToolUseBlock,
        ctx: ToolContext,
        *,
        state: AgentRuntimeState | None = None,
        approved_ids: frozenset[str] = frozenset(),
    ) -> ToolDispatchOutcome:
        """Validate, check approval/risk, execute tool, and format ToolResultBlock."""
        tool = self._registry.find(call.name)
        if tool is None:
            avail = ", ".join(self._registry.names()) or "none"
            err = f"Unknown tool {call.name!r}. Available tools: {avail}."
            st = DispatchStatus.unknown_tool
            return _out(call, st, f"{err} Pick a valid tool.", True)

        if (pe := self._policy_engine or ctx.extra.get("policy_engine")) is not None:
            dec = await pe.authorize_tool(call.name, risk_level=tool.risk)
            if not dec.allowed:
                return _out(
                    call, DispatchStatus.denied, f"PolicyDenied: {dec.reason}", True
                )
        needs_approval, risk, reason = self._check_needs_approval(tool, call, ctx)
        if needs_approval and call.id not in approved_ids:
            return await self._halt_for_approval(call, ctx, risk, reason, state=state)

        result = await self._executor.execute(call.name, call.input, ctx)
        untr = call.name in UNTRUSTED_TOOL_NAMES
        content, wrapped = _format_tool_output(call.name, result, untr)
        kw: dict[str, Any] = {"untrusted": wrapped, "tool_result": result, "risk": risk}
        return _out(call, DispatchStatus.executed, content, not result.ok, **kw)

    async def dispatch_batch(
        self,
        calls: Sequence[ToolUseBlock],
        ctx: ToolContext,
        *,
        state: AgentRuntimeState | None = None,
        approved_ids: frozenset[str] = frozenset(),
    ) -> BatchDispatchOutcome:
        """Dispatch a batch of ToolUseBlocks (parallelizing safe read-only batches)."""
        if not calls:
            return BatchDispatchOutcome(items=())

        async def run(c: ToolUseBlock) -> ToolDispatchOutcome:
            return await self.dispatch_one(
                c, ctx, state=state, approved_ids=approved_ids
            )

        can_parallel = len(calls) > 1 and all(
            (t := self._registry.find(c.name)) is not None
            and t.read_only
            and not self._check_needs_approval(t, c, ctx)[0]
            for c in calls
        )
        if can_parallel:
            outs = tuple(await asyncio.gather(*(run(c) for c in calls)))
            return BatchDispatchOutcome(items=outs, executed_in_parallel=True)

        items: list[ToolDispatchOutcome] = []
        for c in calls:
            items.append(out := await run(c))
            if out.status == DispatchStatus.awaiting_approval:
                break
        pids = tuple(x.approval_id for x in items if x.approval_id is not None)
        halted = any(x.status == DispatchStatus.awaiting_approval for x in items)
        return BatchDispatchOutcome(
            items=tuple(items), halted_for_approval=halted, pending_approval_ids=pids
        )

    async def _halt_for_approval(
        self,
        call: ToolUseBlock,
        ctx: ToolContext,
        risk: RiskLevel,
        reason: str,
        *,
        state: AgentRuntimeState | None = None,
    ) -> ToolDispatchOutcome:
        aid, desc = new_approval_id(), f"{call.name}({call.input})"
        expires = utc_now() + timedelta(seconds=self._approval_ttl_s)
        ev_d: dict[str, Any] = {"approval_id": aid, "action": desc, "risk": risk}
        ev_d["expires_at"] = expires
        if state is not None:
            state.status = TaskStatus.waiting_user
            q, opts = f"Approval required: {desc}", ["approve", "deny"]
            ask_d = {"question": q, "options": opts, "allow_free_text": False}
            state.pending_ask = PendingAsk.model_validate({**ask_d, "approval_id": aid})
            sid = ctx.resolved_step_id
            ap = PendingApproval.model_validate({**ev_d, "step_id": sid})
            state.pending_approvals[aid] = ap
        if (emitter := self._emitter or ctx.event_emitter) is not None:
            ev = ApprovalRequested.model_validate(ev_d)
            tid, pl = ctx.resolved_task_id, ev.model_dump(mode="json")
            await emitter.emit(tid, EventType.approval_requested, pl)
        msg = f"Approval required for {call.name!r} (id={aid}, "
        msg += f"risk={risk.value}, reason={reason})."
        st = DispatchStatus.awaiting_approval
        return _out(call, st, msg, True, risk=risk, approval_id=aid)


__all__ = (
    "BatchDispatchOutcome DispatchStatus ToolDispatchOutcome "
    "ToolDispatcher UNTRUSTED_TOOL_NAMES"
).split()
