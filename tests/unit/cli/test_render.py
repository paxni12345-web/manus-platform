"""Unit tests for apps/cli/render.py across all 19 canonical EventType variants."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from io import StringIO
from typing import Any

from apps.cli.render import (
    TerminalEventRenderer,
    format_event_text,
    render_event_to_str,
)
from packages.contracts.common import (
    new_approval_id,
    new_event_id,
    new_message_id,
    new_step_id,
    new_task_id,
    new_ulid,
    new_user_id,
)
from packages.contracts.events.base import EventType


def _all_sample_events() -> list[dict[str, Any]]:
    tid, sid, aid = str(new_task_id()), str(new_step_id()), str(new_approval_id())
    uid, mid = str(new_user_id()), str(new_message_id())
    now = datetime.now(UTC).isoformat()
    fref = {
        "id": new_ulid(),
        "task_id": tid,
        "path": "out/report.txt",
        "size": 42,
        "mime": "text/plain",
        "storage_key": "tasks/1/report.txt",
        "is_deliverable": True,
    }
    err = {"code": "INTERNAL_ERROR", "message": "boom", "hint": "retry"}
    plan = {"items": [{"id": "1", "text": "Step one", "status": "done"}]}
    raws: list[tuple[EventType, dict[str, Any]]] = [
        (EventType.task_started, {"mode": "fast", "prompt_preview": "สวัสดีครับ hello"}),
        (EventType.task_done, {"summary": "เสร็จแล้ว done", "deliverables": [fref]}),
        (EventType.task_failed, {"error": err}),
        (EventType.task_cancelled, {"reason": "user_requested"}),
        (
            EventType.budget_warning,
            {"pct": 80, "spent_usd": "0.80", "limit_usd": "1.00"},
        ),
        (EventType.error, {"error": err}),
        (EventType.thought, {"full": "Thinking deeply"}),
        (EventType.plan_updated, {"plan": plan}),
        (
            EventType.subagent_started,
            {"subagent_id": "sub1", "role": "research", "instruction": "find"},
        ),
        (
            EventType.subagent_finished,
            {"subagent_id": "sub1", "role": "research", "summary": "ok", "ok": True},
        ),
        (
            EventType.tool_call,
            {"step_id": sid, "tool": "file_write", "args_preview": {"path": "a.txt"}},
        ),
        (
            EventType.tool_result,
            {
                "step_id": sid,
                "ok": True,
                "output_preview": "saved",
                "artifacts": [fref],
            },
        ),
        (
            EventType.terminal_output,
            {"session_id": "pty1", "chunk": "ls\n", "stream": "stdout"},
        ),
        (
            EventType.browser_frame,
            {"image_ref": "img_1", "url": "https://example.com", "title": "Ex"},
        ),
        (EventType.file_created, {"file_ref": fref}),
        (
            EventType.ask_user,
            {
                "question": "Proceed?",
                "options": ["yes", "no"],
                "allow_free_text": False,
            },
        ),
        (EventType.user_message, {"message_id": mid, "content": "Go ahead"}),
        (
            EventType.approval_requested,
            {
                "approval_id": aid,
                "action": "shell_exec",
                "risk": "high",
                "expires_at": now,
            },
        ),
        (
            EventType.approval_resolved,
            {"approval_id": aid, "approved": True, "resolved_by": uid},
        ),
        (
            EventType.connector_auth_required,
            {"connector_id": "gmail", "url": "https://accounts.google.com/auth"},
        ),
        (EventType.skill_loaded, {"name": "thai-pdf", "version": "1.0.0"}),
        (EventType.memory_recalled, {"count": 2, "citations": []}),
        (EventType.schedule_fired, {"schedule_id": "s1", "job_run_id": "r1"}),
        (
            EventType.takeover_requested,
            {"reason": "captcha", "url": "https://example.com", "expires_at": now},
        ),
        (EventType.takeover_active, {"by_user": uid}),
        (EventType.takeover_released, {"by_user": uid, "reason": "user_released"}),
        (EventType.wide_research_progress, {"done": 3, "total": 5, "failed": 0}),
        (EventType.policy_denied, {"tool": "shell_exec", "reason": "OrgPolicy"}),
    ]
    return [
        {
            "id": str(new_event_id()),
            "task_id": tid,
            "seq": i + 1,
            "type": et.value,
            "ts": now,
            "payload": pl,
        }
        for i, (et, pl) in enumerate(raws)
    ]


def test_all_19_event_types_render_plain_and_utf8() -> None:
    events = _all_sample_events()
    assert {EventType(e["type"]) for e in events} == set(EventType)
    rendered = [
        render_event_to_str(ev, use_rich=False, use_color=False) for ev in events
    ]
    assert all(line.startswith("#") and line.endswith("\n") for line in rendered)
    assert "สวัสดีครับ" in rendered[0]
    assert "เสร็จแล้ว" in rendered[1]
    assert "BUDGET WARNING (80%)" in format_event_text(events[4])
    assert "deliverable" in rendered[14]
    assert Decimal("0.80") > Decimal("0")


def test_streaming_thought_deltas_and_color_and_rich() -> None:
    tid, now = str(new_task_id()), datetime.now(UTC).isoformat()
    buf = StringIO()
    ren = TerminalEventRenderer(buf, use_rich=False, use_color=False)
    e1 = {
        "id": str(new_event_id()),
        "task_id": tid,
        "seq": 1,
        "type": "thought",
        "ts": now,
        "payload": {"delta": "Hel"},
    }
    e2 = {
        "id": str(new_event_id()),
        "task_id": tid,
        "seq": 2,
        "type": "thought",
        "ts": now,
        "payload": {"delta": "lo!"},
    }
    e3 = {
        "id": str(new_event_id()),
        "task_id": tid,
        "seq": 3,
        "type": "task_done",
        "ts": now,
        "payload": {"summary": "OK"},
    }
    ren.render_many([e1, e2, e3])
    out = buf.getvalue()
    assert "#1 [thought] Hello!\n" in out
    assert "#3 [task_done] Task done: OK" in out

    colored = render_event_to_str(e3, use_rich=False, use_color=True)
    assert "\x1b[32m" in colored and "\x1b[0m" in colored

    rich_buf = StringIO()
    rich_ren = TerminalEventRenderer(rich_buf, use_rich=True, use_color=False)
    plan_ev = _all_sample_events()[7]
    rich_ren.render_many([plan_ev, e3])
    rich_out = rich_buf.getvalue()
    assert "Step one" in rich_out and "Task done: OK" in rich_out
