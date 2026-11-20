"""Unit tests for FIFO user steering inbox across local, DB, and Redis feeds."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from packages.agent_core.inbox import TaskInbox, control_channel
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.checkpoint import PendingAsk
from packages.contracts.common import new_task_id, utc_now
from packages.contracts.llm import LLMRole, TextBlock
from packages.contracts.task import TaskStatus


@dataclass
class _DbRow:
    id: str
    role: str
    content: Any
    created_at: datetime
    attachments: tuple[dict[str, Any], ...] = ()


class FakeMessageRepo:
    """In-memory MessageRepoPort returning chronological task messages."""

    def __init__(self, rows: list[_DbRow] | None = None) -> None:
        self.rows: list[_DbRow] = list(rows or [])

    async def list_for_task(
        self, tid: str, *, limit: int | None = None
    ) -> list[_DbRow]:
        return self.rows[:limit] if limit is not None else list(self.rows)


def test_local_fifo_ordering_and_deduplication() -> None:
    """Local push/drain strictly preserves FIFO order and drops zero messages."""
    inbox = TaskInbox(new_task_id())
    assert inbox.push("   ") is None
    for i in range(1, 6):
        msg = inbox.push(f"step-{i}", message_id=f"m-{i}")
        assert msg is not None
    # Duplicate message_id ignored; new distinct message still appended in FIFO tail.
    assert inbox.push("duplicate", message_id="m-3") is None
    assert inbox.push("step-6", message_id="m-6") is not None
    assert inbox.pending_count == 6

    drained = inbox.drain()
    assert [m.content for m in drained] == [f"step-{i}" for i in range(1, 7)]
    assert inbox.pending_count == 0
    assert inbox.drain() == []


async def test_sync_from_repo_skips_seen_and_non_user_rows() -> None:
    """DB sync loads unseen user messages in order without replaying seen IDs."""
    now = utc_now()
    repo = FakeMessageRepo(
        [
            _DbRow(id="m1", role="user", content="initial prompt", created_at=now),
            _DbRow(id="m2", role="assistant", content="working", created_at=now),
            _DbRow(
                id="m3",
                role="user",
                content=[{"type": "text", "text": "please include CSV"}],
                created_at=now,
            ),
            _DbRow(
                id="m4", role="user", content={"text": "also summary"}, created_at=now
            ),
        ]
    )
    inbox = TaskInbox(new_task_id(), message_repo=repo, initial_seen_ids=("m1",))

    added = await inbox.sync_from_repo()
    assert added == 2
    assert await inbox.sync_from_repo() == 0

    drained = inbox.drain()
    assert [m.id for m in drained] == ["m3", "m4"]
    assert [m.content for m in drained] == ["please include CSV", "also summary"]
    assert all(m.source == "db" for m in drained)


async def test_redis_control_channel_preserves_order(fake_redis: Any) -> None:
    """Redis Pub/Sub frames enqueue in arrival order and trigger wakeup cleanly."""
    tid = new_task_id()
    chan = control_channel(tid)
    assert chan == f"task:{tid}:control"

    inbox = TaskInbox(tid, redis_client=fake_redis, poll_interval_s=0.01)
    await inbox.start_listener()
    try:
        await fake_redis.publish(
            chan,
            '{"type": "steer", "message_id": "r1", '
            '"content": "first", "interrupt": true}',
        )
        await fake_redis.publish(
            chan,
            '{"type": "user_message", "message_id": "r2", "content": "second"}',
        )
        await fake_redis.publish(chan, "third plain")

        deadline = asyncio.get_running_loop().time() + 1.5
        while inbox.pending_count < 3 and asyncio.get_running_loop().time() < deadline:
            await inbox.wait_for_message(timeout_s=0.02)
            await asyncio.sleep(0.01)

        msgs = inbox.drain()
        assert [m.content for m in msgs] == ["first", "second", "third plain"]
        assert msgs[0].priority == "interrupt"
        assert msgs[1].priority == "normal"
        assert all(m.source == "redis" for m in msgs)
    finally:
        await inbox.stop_listener()


def test_inject_into_state_appends_turns_and_resumes_waiting_user() -> None:
    """Injecting queued messages clears pending_ask, resumes running, keeps order."""
    tid = new_task_id()
    inbox = TaskInbox(tid)
    state = AgentRuntimeState(
        task_id=tid,
        status=TaskStatus.waiting_user,
        pending_ask=PendingAsk(question="Which format?", allow_free_text=True),
    )

    same, none_drained = inbox.inject_into_state(state)
    assert same is state
    assert none_drained == []

    inbox.push("Use Markdown", message_id="s1")
    inbox.push("And keep it short", message_id="s2")
    next_state, injected = inbox.inject_into_state(state)

    assert next_state is not state
    assert next_state.status == TaskStatus.running
    assert next_state.pending_ask is None
    assert state.status == TaskStatus.waiting_user
    assert [m.id for m in injected] == ["s1", "s2"]
    assert len(next_state.messages) == 2
    assert all(m.role == LLMRole.user for m in next_state.messages)
    texts = [
        b.text
        for msg in next_state.messages
        for b in msg.content
        if isinstance(b, TextBlock)
    ]
    assert texts == ["Use Markdown", "And keep it short"]
