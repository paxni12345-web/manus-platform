"""Terminal renderer for live and replayed events using rich with plain fallback.

Callers: apps/cli/main.py, scripts/replay_task.py, and CLI rendering tests.
Constraints: Uses packages.contracts.events; preserves Thai/English UTF-8 text.
"""

from __future__ import annotations

import importlib
import json
import sys
from collections.abc import Iterable, Mapping
from io import StringIO
from typing import Any, TextIO

from packages.contracts.events.base import EventType
from packages.contracts.events.union import AnyEvent, parse_event

_TODO = {"pending": "[ ]", "in_progress": "[>]", "done": "[x]", "blocked": "[!]"}
_ANSI_BASE = {"dim": "\x1b[2m", "cyan": "\x1b[36m", "green": "\x1b[32m"}
_ANSI = _ANSI_BASE | {"yellow": "\x1b[33m", "red": "\x1b[31m", "magenta": "\x1b[35m"}
_TONE_A = {"task_failed": "red", "error": "red", "task_done": "green", "thought": "dim"}
_TONE_B = {
    "budget_warning": "yellow",
    "ask_user": "yellow",
    "approval_requested": "yellow",
}
_TONE_C = {"tool_call": "cyan", "plan_updated": "cyan", "subagent_started": "magenta"}
_TONES = _TONE_A | _TONE_B | _TONE_C | {"subagent_finished": "magenta"}
_PANELS = {"task_done", "task_failed", "budget_warning", "ask_user"}


def _payload(ev: AnyEvent) -> dict[str, Any]:
    p: Any = ev.payload
    return dict(p.model_dump(mode="json")) if hasattr(p, "model_dump") else dict(p)


def _trunc(val: Any, limit: int = 160) -> str:
    s = " ".join(str(val).split())
    return s if len(s) <= limit else f"{s[: limit - 3]}..."


def _fmt_err(label: str, d: dict[str, Any]) -> str:
    err = d.get("error") or {}
    hint = f" (hint: {err['hint']})" if err.get("hint") else ""
    return f"{label} [{err.get('code', 'ERROR')}]: {err.get('message', '')}{hint}"


def _fmt_plan(d: dict[str, Any]) -> str:
    items = list((d.get("plan") or {}).get("items", []))
    if not items:
        return "Plan updated: (empty)"
    rows = []
    for i in items:
        mark = _TODO.get(str(i.get("status", "pending")), "[ ]")
        rows.append(f"  {mark} {i.get('id', '?')}: {i.get('text', '')}")
    return "Plan updated:\n" + "\n".join(rows)


def _format_body(et: EventType, d: dict[str, Any]) -> str:
    g = d.get
    if et == EventType.task_started:
        return f"Task started ({g('mode', '?')}): {_trunc(g('prompt_preview', ''))}"
    if et == EventType.task_done:
        paths = [x.get("path", "") for x in g("deliverables", [])]
        dlv = f" deliverables={paths}" if paths else ""
        return f"Task done: {g('summary', '')}{dlv}"
    if et in {EventType.task_failed, EventType.error}:
        return _fmt_err("Task failed" if et == EventType.task_failed else "Error", d)
    if et == EventType.task_cancelled:
        return f"Task cancelled: {g('reason', '')}"
    if et == EventType.budget_warning:
        s, lim = g("spent_usd", "0"), g("limit_usd", "0")
        return f"BUDGET WARNING ({g('pct', '?')}%): ${s} / ${lim}"
    if et == EventType.thought:
        return f"Thought: {d['delta'] if g('delta') is not None else g('full', '')}"
    if et == EventType.plan_updated:
        return _fmt_plan(d)
    if et in {EventType.subagent_started, EventType.subagent_finished}:
        tag = f"{g('role', '?')}:{g('subagent_id', '?')}"
        if et == EventType.subagent_started:
            return f"Subagent started [{tag}]: {_trunc(g('instruction', ''), 140)}"
        st = "ok" if g("ok", True) else "failed"
        return f"Subagent finished [{tag}] ({st}): {_trunc(g('summary', ''), 140)}"
    if et == EventType.tool_call:
        args = _trunc(json.dumps(g("args_preview") or {}, ensure_ascii=False), 120)
        return f"Tool call [{g('step_id', '?')}] {g('tool', '?')}({args})"
    if et == EventType.tool_result:
        st, err = ("OK" if g("ok") else "ERR"), (g("error") or {})
        arts = [str(a.get("path", "")) for a in g("artifacts", [])]
        ok_b = bool(g("ok"))
        body = (
            str(err["message"])
            if not ok_b and "message" in err
            else _trunc(g("output_preview", ""))
        )
        art_s = f" artifacts={arts}" if arts else ""
        return f"Tool result [{g('step_id', '?')}] {st}: {body}{art_s}"
    if et == EventType.terminal_output:
        src = f"{g('stream', 'stdout')}:{g('session_id', '-')}"
        return f"[{src}] {str(g('chunk', '')).rstrip()}"
    if et == EventType.browser_frame:
        return f"Browser [{g('title', '')}] {g('url', '')} ({g('image_ref', '')})"
    if et == EventType.file_created:
        f = g("file_ref") or {}
        tag = " deliverable" if f.get("is_deliverable") else ""
        return f"File created{tag}: {f.get('path', '?')} ({f.get('size', 0)} B)"
    if et == EventType.ask_user:
        opts = f" options={list(d['options'])}" if g("options") else ""
        return f"Ask user: {g('question', '')}{opts}"
    if et == EventType.user_message:
        return f"User: {g('content', '')}"
    if et == EventType.approval_requested:
        aid, act = g("approval_id", "?"), g("action", "")
        return f"Approval [{g('risk', '?')}] id={aid}: {act}"
    if et == EventType.approval_resolved:
        aid, ok, by = g("approval_id", "?"), g("approved", False), g("resolved_by", "?")
        return f"Approval resolved id={aid} approved={ok} by={by}"
    return _format_ext_body(et, d)


def _format_ext_body(et: EventType, d: dict[str, Any]) -> str:
    g = d.get
    if et == EventType.connector_auth_required:
        return f"Connector auth required [{g('connector_id', '?')}]: {g('url', '')}"
    if et == EventType.skill_loaded:
        return f"Skill loaded: {g('name', '?')} ({g('version', '-')})"
    if et == EventType.memory_recalled:
        return f"Memory recalled: {g('count', 0)} item(s)"
    if et == EventType.schedule_fired:
        return f"Schedule fired: {g('schedule_id', '?')} run={g('job_run_id', '-')}"
    if et == EventType.takeover_requested:
        return f"Takeover requested ({g('reason', '?')}): {g('url', '')}"
    if et == EventType.takeover_active:
        return f"Takeover active by={g('by_user', '-')}"
    if et == EventType.takeover_released:
        return f"Takeover released ({g('reason', '')})"
    if et == EventType.wide_research_progress:
        return (
            f"Wide research: {g('done', 0)}/{g('total', 0)} (failed={g('failed', 0)})"
        )
    return f"Policy denied [{g('tool', '?')}]: {g('reason', '')}"


def format_event_text(event: AnyEvent | Mapping[str, Any]) -> str:
    """Format any validated or raw platform event into readable plain UTF-8 text."""
    ev = parse_event(event) if isinstance(event, Mapping) else event
    et = EventType(ev.type)
    return f"#{ev.seq} [{et.value}] {_format_body(et, _payload(ev))}"


def _tone(et: EventType, data: dict[str, Any]) -> str:
    if et == EventType.tool_result:
        return "green" if data.get("ok") else "red"
    return _TONES.get(et.value, "")


class TerminalEventRenderer:
    """Stateful terminal event renderer using rich when available and plain fallback."""

    def __init__(
        self,
        stream: TextIO | None = None,
        *,
        use_rich: bool = True,
        use_color: bool | None = None,
    ) -> None:
        self._stream: TextIO = sys.stdout if stream is None else stream
        isatty = bool(getattr(self._stream, "isatty", lambda: False)())
        self._use_color = isatty if use_color is None else use_color
        self._streaming_thought = False
        self._console: Any = None
        self._panel_cls: Any = None
        self._table_cls: Any = None
        if use_rich:
            try:
                im = importlib.import_module
                self._panel_cls = im("rich.panel").Panel
                self._table_cls = im("rich.table").Table
                con_cls = im("rich.console").Console
                self._console = con_cls(
                    file=self._stream,
                    no_color=not self._use_color,
                    force_terminal=self._use_color,
                    soft_wrap=True,
                )
            except ImportError:
                pass

    def flush(self) -> None:
        """Close any inline streaming thought line and flush the output stream."""
        if self._streaming_thought:
            self._stream.write("\n")
            self._streaming_thought = False
        self._stream.flush()

    def render(self, event: AnyEvent | Mapping[str, Any]) -> None:
        """Render one event to the configured output stream."""
        ev = parse_event(event) if isinstance(event, Mapping) else event
        et, data = EventType(ev.type), _payload(ev)
        if et == EventType.thought and data.get("delta") is not None:
            if not self._streaming_thought:
                self._write(f"#{ev.seq} [thought] ", "dim")
                self._streaming_thought = True
            self._stream.write(str(data["delta"]))
            self._stream.flush()
            return
        self.flush()
        if self._console is not None and self._render_rich(ev.seq, et, data):
            self._stream.flush()
            return
        self._write(f"{format_event_text(ev)}\n", _tone(et, data))
        self._stream.flush()

    def render_many(self, events: Iterable[AnyEvent | Mapping[str, Any]]) -> None:
        """Render a sequence or iterator of events and flush at completion."""
        for item in events:
            self.render(item)
        self.flush()

    def _write(self, text: str, tone: str) -> None:
        code = _ANSI.get(tone, "") if self._use_color else ""
        self._stream.write(f"{code}{text}\x1b[0m" if code else text)

    def _render_rich(self, seq: int, et: EventType, data: dict[str, Any]) -> bool:
        if et == EventType.plan_updated and self._table_cls is not None:
            tbl = self._table_cls(title=f"#{seq} Plan")
            for col in ("State", "ID", "Task"):
                tbl.add_column(col)
            for i in (data.get("plan") or {}).get("items", []):
                st = _TODO.get(str(i.get("status", "pending")), "[ ]")
                tbl.add_row(st, str(i.get("id", "")), str(i.get("text", "")))
            self._console.print(tbl)
            return True
        if et.value in _PANELS and self._panel_cls is not None:
            style, body = _tone(et, data) or "cyan", _format_body(et, data)
            self._console.print(
                self._panel_cls(body, title=f"#{seq} {et.value}", border_style=style)
            )
            return True
        return False


def render_event(
    event: AnyEvent | Mapping[str, Any],
    *,
    stream: TextIO | None = None,
    use_rich: bool = True,
    use_color: bool | None = None,
) -> None:
    """Convenience one-shot helper to render a single event to a stream."""
    r = TerminalEventRenderer(stream=stream, use_rich=use_rich, use_color=use_color)
    r.render(event)
    r.flush()


def render_event_to_str(
    event: AnyEvent | Mapping[str, Any],
    *,
    use_rich: bool = False,
    use_color: bool = False,
) -> str:
    """Render a single event into an in-memory UTF-8 string."""
    buf = StringIO()
    render_event(event, stream=buf, use_rich=use_rich, use_color=use_color)
    return buf.getvalue()


__all__ = ["TerminalEventRenderer", "format_event_text"] + [
    "render_event",
    "render_event_to_str",
]
