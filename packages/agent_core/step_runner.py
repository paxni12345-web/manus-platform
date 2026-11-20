"""Single ReAct step runner (context -> LLM -> idempotent tool calls)."""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import packages.agent_core.budget as _bm
import packages.agent_core.cancel_token as _ct
import packages.agent_core.error_recovery as _er
import packages.agent_core.idempotency as _id
import packages.agent_core.modes as _md
import packages.agent_core.state as _st
import packages.agent_core.tool_dispatcher as _td
import packages.contracts as _c
import packages.llm as _lm
from packages.agent_core.context_builder import ContextBuilder
from packages.agent_core.loop_detector import LoopDetectionResult, LoopDetector
from packages.llm.streaming import StreamAccumulator
from packages.tools.base import ToolContext

_St = _st.AgentRuntimeState
_Tok = _ct.CancelToken | None
_Repo = _id.StepRepoPort | None
_Do = _td.ToolDispatchOutcome
_Ctrl = tuple[_St, bool, str | None, str, tuple[_c.FileRef, ...], tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class StepOutcome:
    """Result of executing a single ReAct step against the LLM and toolset."""

    state: _St
    steps: tuple[_c.Step, ...] = ()
    response: _c.LLMResponse | None = None
    thought: str = ""
    tool_calls: tuple[_c.ToolUseBlock, ...] = ()
    dispatch_outcome: _td.BatchDispatchOutcome | None = None
    finished: bool = False
    paused: bool = False
    pause_reason: str | None = None
    summary: str = ""
    deliverables: tuple[_c.FileRef, ...] = ()
    assumptions: tuple[str, ...] = ()
    loop_detected: LoopDetectionResult | None = None
    replayed: bool = False
    cost_usd: Decimal = Decimal("0")


def _guard(tok: _Tok, bgt: _bm.BudgetTracker | None = None) -> None:
    if tok:
        tok.raise_if_cancelled()
    if bgt:
        bgt.sync_elapsed()
        bgt.raise_if_exceeded()


def _rec(st: _St, c: Any, sid: _c.StepId, ch: Any = None, meta: Any = None) -> _c.Step:
    nm, ag = (c.name, dict(c.input)) if c else ("llm_reply", {})
    d: dict[str, Any] = {"id": sid, "task_id": st.task_id, "seq": st.step_seq + 1}
    d.update(tool=nm, args=ag, status=ch.status if ch else _c.StepStatus.completed)
    if ch:
        d.update(result_ref=ch.result_ref, duration_ms=ch.duration_ms)
    if meta:
        d.update(tokens_in=meta[0], tokens_out=meta[1], cost_usd=meta[2])
    return _c.Step.model_validate(d)


def _halt(x: _c.ToolUseBlock) -> _Do:
    b = _c.ToolResultBlock(tool_use_id=x.id, content="Halted.", is_error=True)
    d: dict[str, Any] = {"tool_use_id": x.id, "tool_name": x.name}
    return _Do(status=_td.DispatchStatus.denied, block=b, **d)


def _ctrl(st: _St, it: _Do, c: _c.ToolUseBlock, sid: _c.StepId, sm: str) -> _Ctrl:
    tr, inp = it.tool_result, c.input
    if it.tool_name == "finish" and tr and tr.ok:
        o = tr.output if isinstance(tr.output, Mapping) else {}
        ra = o.get("assumptions") or inp.get("assumptions") or ()
        is_s = isinstance(ra, Sequence) and not isinstance(ra, str)
        asm, dlv = tuple(map(str, ra)) if is_s else (), tuple(tr.artifacts)
        paths = list(dict.fromkeys([*st.artifacts, *(f.path for f in dlv)]))
        st = st.model_copy(update={"deliverables": list(dlv), "artifacts": paths})
        msg = str(o.get("summary") or inp.get("summary") or sm or "Done.")
        return st, True, None, msg, dlv, asm
    if it.status == _td.DispatchStatus.awaiting_approval:
        if (aid := it.approval_id) is not None:
            pk: dict[str, Any] = {"risk": it.risk, "step_id": sid}
            pa = _st.PendingApproval(approval_id=aid, action=f"{c.name}({inp})", **pk)
            ak: dict[str, Any] = {"allow_free_text": False, "approval_id": aid}
            q, ops = f"Approval: {c.name}", ["approve", "deny"]
            ask = _c.PendingAsk(question=q, options=ops, **ak)
            pas = {**st.pending_approvals, aid: pa}
            st = st.model_copy(update={"pending_ask": ask, "pending_approvals": pas})
        return st, False, "approval_required", sm, (), ()
    if tr and (ps := tr.pause_signal) is not None:
        if ps.reason == "ask_user":
            q = ps.question or str(inp.get("question") or "Clarify.")
            ak2: dict[str, Any] = {"options": list(ps.options)}
            ak2["allow_free_text"] = ps.allow_free_text
            ask = _c.PendingAsk(question=q, approval_id=ps.approval_id, **ak2)
            st = st.model_copy(update={"pending_ask": ask})
        return st, False, ps.reason, sm, (), ()
    return st, False, None, sm, (), ()


class StepRunner:
    """Executes one ReAct turn: build context -> LLM -> idempotent tool calls."""

    def __init__(
        self, *, llm_client: Any, tool_dispatcher: _td.ToolDispatcher, **deps: Any
    ) -> None:
        g = deps.get
        self.llm_client, self.tool_dispatcher = llm_client, tool_dispatcher
        self.context_builder = g("context_builder") or ContextBuilder()
        self.budget: _bm.BudgetTracker | None = g("budget")
        self.cancel_token: _Tok = g("cancel_token")
        self.idempotency = g("idempotency") or _id.StepIdempotencyStore()
        self.loop_detector = g("loop_detector") or LoopDetector()
        self.error_recovery = g("error_recovery") or _er.ErrorRecoveryManager()
        self.emitter: _c.EventEmitterPort | None = g("emitter")
        self.step_repo: _Repo = g("step_repo")
        self.cost_calculator = g("cost_calculator") or _lm.CostCalculator()
        self.model: str | None = g("model")
        self.stream: bool = bool(g("stream", False))

    async def _chat(self, req: _c.LLMRequest, st: _St) -> _c.LLMResponse:
        cli = self.llm_client
        kw = {"role": "executor", "mode": st.mode, "task_id": str(st.task_id)}
        if self.stream and hasattr(cli, "stream"):
            acc, em = StreamAccumulator(), self.emitter

            async def _drain(it: Any) -> None:
                async for ev in it:
                    acc.feed(ev)
                    if ev.type == _lm.StreamEventType.text_delta and ev.text and em:
                        pl = _c.Thought(delta=ev.text).model_dump(mode="json")
                        await em.emit(st.task_id, _c.EventType.thought, pl)

            try:
                await _drain(cli.stream(req, **kw))
            except TypeError:
                await _drain(cli.stream(req))
            return acc.build(default_model=req.model)
        try:
            raw = await cli.chat(req, **kw)
        except TypeError:
            raw = await cli.chat(req)
        R = _c.LLMResponse
        return raw if isinstance(raw, R) else R.model_validate(raw)

    async def _call_llm(
        self, st: _St, sp: Sequence[_c.ToolSpec], mid: str, tok: _Tok
    ) -> tuple[_St, _c.LLMResponse]:
        cb, er = self.context_builder, self.error_recovery
        b = await cb.build(st, model=mid, tools=sp)
        if b.compacted and (s := b.compacted_summary):
            u = {"notes_summary": s, "messages": list(b.messages)}
            st = st.model_copy(update=u)
        try:
            c1 = self._chat(b.request, st)
            return st, await (tok.run_with_cancel(c1) if tok else c1)
        except Exception as exc:
            ek: dict[str, Any] = {
                "step_key": f"llm:{st.step_seq + 1}",
                "task_id": st.task_id,
                "source": _er.ErrorSource.llm,
            }
            dec = await er.handle_error(exc, state=st, **ek)
            fc = dec.strategy == _er.RecoveryStrategy.compact_context
            if not (fc or dec.should_retry):
                raise
            if not fc and (g := dec.llm_guidance):
                blk: list[_c.ContentBlock] = [_c.TextBlock(text=g)]
                st = st.append_message(_c.LLMMessage(role=_c.LLMRole.user, content=blk))
            b2 = await cb.build(st, model=mid, tools=sp, force_compact=fc)
            c2 = self._chat(b2.request, st)
            return st, await (tok.run_with_cancel(c2) if tok else c2)

    async def _exec_one(
        self, st: _St, c: _c.ToolUseBlock, ctx: ToolContext, repo: _Repo
    ) -> tuple[_id.CachedStepOutcome, _Do]:
        t0, dsp = time.monotonic(), self.tool_dispatcher

        def _m(it: _Do) -> dict[str, Any]:
            tr, S, D = it.tool_result, _c.StepStatus, _td.DispatchStatus
            ok = S.completed if (tr is None or tr.ok) else S.failed
            mp = {D.awaiting_approval: S.running, D.denied: S.skipped}
            sv, ms = mp.get(it.status, ok), max(0, int((time.monotonic() - t0) * 1000))
            return {
                "status": sv,
                "result_ref": str(it.block.content)[:500],
                "duration_ms": ms,
            }

        ikw: dict[str, Any] = {"task_id": st.task_id, "seq": st.step_seq + 1}
        ikw |= {"tool": c.name, "args": c.input, "step_repo": repo}
        out = await self.idempotency.execute_idempotent(
            executor=lambda sid: dsp.dispatch_one(c, ctx.with_step(sid)),
            extract_metrics=_m,
            **ikw,
        )
        if isinstance(out.result, _Do):
            return out, out.result
        txt, fail = out.result_ref or "Replayed.", out.status == _c.StepStatus.failed
        te = _c.ToolError(code=_c.ErrorCode.INTERNAL_ERROR, message=txt[:200])
        tr = _c.ToolResult(ok=not fail, output=txt, error=te if fail else None)
        blk = _c.ToolResultBlock(tool_use_id=c.id, content=txt, is_error=fail)
        d: dict[str, Any] = {"status": _td.DispatchStatus.executed, "tool_result": tr}
        return out, _Do(tool_use_id=c.id, tool_name=c.name, block=blk, **d)

    async def run_step(
        self,
        state: _St,
        *,
        tool_context: ToolContext | None = None,
        tools: Sequence[_c.ToolSpec] | None = None,
        budget: _bm.BudgetTracker | None = None,
        cancel_token: _Tok = None,
        step_repo: _Repo = None,
    ) -> StepOutcome:
        """Execute a single think-act-observe step and return its StepOutcome."""
        tok, bgt = cancel_token or self.cancel_token, budget or self.budget
        repo, em, tid = step_repo or self.step_repo, self.emitter, state.task_id
        _guard(tok, bgt)
        r = self.tool_dispatcher.registry
        specs = list(tools) if tools is not None else r.specs()
        mid = self.model or _md.get_mode_policy(state.mode).executor_model
        state, resp = await self._call_llm(state, specs, mid, tok)
        _guard(tok)
        u = resp.usage
        cost = self.cost_calculator.calculate_cost(resp.model, u, allow_unknown=True)
        meta = (u.tokens_in, u.tokens_out, cost)
        am = _c.LLMMessage(role=_c.LLMRole.assistant, content=list(resp.content))
        bs = [b.text.strip() for b in resp.content if isinstance(b, _c.TextBlock)]
        state = state.append_message(am).add_spend(cost)
        thought = "\n".join(t for t in bs if t)
        if thought and em:
            pl = _c.Thought(full=thought).model_dump(mode="json")
            await em.emit(tid, _c.EventType.thought, pl)
        if bgt:
            if ws := await bgt.check_and_emit(tid, em, cost_usd=cost, steps=1):
                s_w = sorted({*state.budget_warnings_sent, *(int(w.pct) for w in ws)})
                state = state.model_copy(update={"budget_warnings_sent": s_w})
            bgt.raise_if_exceeded()
        calls = tuple(b for b in resp.content if isinstance(b, _c.ToolUseBlock))
        if not calls:
            sid = self.idempotency.step_id_for(tid, state.step_seq + 1, "llm_reply", {})
            rec = _rec(state, None, sid, meta=meta)
            okw: dict[str, Any] = {"finished": True, "summary": thought or "Done."}
            okw["cost_usd"] = cost
            return StepOutcome(state.record_step(rec), (rec,), resp, thought, **okw)
        ctx0 = tool_context or ToolContext(task_id=tid, event_emitter=em)
        base_ctx = ctx0.with_step(ctx0.step_id)
        if state.plan.items:
            base_ctx.extra = {**ctx0.extra, "current_plan": state.plan}
        items, recs = list[_Do](), list[_c.Step]()
        dlv, asm = tuple[_c.FileRef, ...](), tuple[str, ...]()
        loop_det, fin, rep, rsn, sm = None, False, False, None, thought
        for idx, call in enumerate(calls):
            _guard(tok)
            if (det := self.loop_detector.record(call.name, call.input)).detected:
                loop_det = det
            co, it = await self._exec_one(state, call, base_ctx, repo)
            rep = rep or co.replayed
            items.append(it)
            rec = _rec(state, call, co.step_id, co, meta if idx == 0 else None)
            recs.append(rec)
            st1 = state.record_step(rec)
            state, fin, rsn, sm, dlv, asm = _ctrl(st1, it, call, co.step_id, sm)
            if rsn is not None or fin:
                items.extend(_halt(x) for x in calls[idx + 1 :])
                break
        pids = tuple(i.approval_id for i in items if i.approval_id)
        h = rsn == "approval_required"
        bk: dict[str, Any] = {"halted_for_approval": h, "pending_approval_ids": pids}
        batch = _td.BatchDispatchOutcome(items=tuple(items), **bk)
        skw: dict[str, Any] = {"response": resp, "thought": thought, "summary": sm}
        skw |= {"tool_calls": calls, "dispatch_outcome": batch, "finished": fin}
        skw |= {"paused": rsn is not None, "pause_reason": rsn, "deliverables": dlv}
        skw |= {"assumptions": asm, "loop_detected": loop_det, "replayed": rep}
        st2 = state.append_message(batch.to_message())
        return StepOutcome(st2, tuple(recs), cost_usd=cost, **skw)


__all__ = ["StepOutcome", "StepRunner"]
