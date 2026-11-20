"""Mid-task user steering inbox queuing follow-up/interrupt messages between steps.

Callers: Agent loop between steps, runtime control listener, and unit tests.
Constraints: Strict FIFO ordering; deduplicates message IDs; zero silent drops.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol, runtime_checkable

import packages.contracts.common as _cm
import packages.contracts.llm as _llm
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.message import AttachmentRef, Role
from packages.contracts.task import TaskStatus

type _Prio = Literal["normal", "interrupt"]
type _InjectRes = tuple[AgentRuntimeState, list["SteeringMessage"]]
logger = logging.getLogger(__name__)


def control_channel(task_id: _cm.TaskId | str) -> str:
    """Return canonical Redis Pub/Sub control channel matching API messages."""
    return f"task:{task_id}:control"


@runtime_checkable
class MessageRepoPort(Protocol):
    """Structural repository port matching MessageRepository.list_for_task."""

    async def list_for_task(self, t: str, *, limit: int | None = None) -> list[Any]: ...


@runtime_checkable
class ControlPubSubPort(Protocol):
    """Minimal async Redis Pub/Sub subscriber interface."""

    async def subscribe(self, channel: str) -> Any: ...
    async def unsubscribe(self, channel: str) -> Any: ...
    async def get_message(self, **kw: Any) -> Any: ...
    async def close(self) -> Any: ...


@dataclass(frozen=True, slots=True)
class SteeringMessage:
    """Queued mid-task user message or steering instruction."""

    id: str
    task_id: str
    content: str
    created_at: datetime
    source: Literal["local", "redis", "db"] = "local"
    attachments: tuple[AttachmentRef, ...] = ()
    priority: _Prio = "normal"

    def to_llm_message(self) -> _llm.LLMMessage:
        """Convert queued steering message into a canonical user LLMMessage."""
        blk: list[_llm.ContentBlock] = [_llm.TextBlock(text=self.content)]
        return _llm.LLMMessage(role=_llm.LLMRole.user, content=blk)


def _extract_text(c: Any) -> str:
    if isinstance(c, str):
        return c
    if isinstance(c, Mapping):
        return str(c.get("text") or c.get("content") or "")
    if isinstance(c, list):
        return "\n".join(p for x in c if (p := _extract_text(x)))
    return str(c or "")


def _parse_frame(raw: Any) -> dict[str, Any] | None:
    if isinstance(raw, Mapping) and "type" in raw and "data" in raw:
        return _parse_frame(raw["data"]) if raw.get("type") == "message" else None
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    if isinstance(raw, str) and (txt := raw.strip()):
        with contextlib.suppress(json.JSONDecodeError):
            if isinstance((dec := json.loads(txt)), Mapping):
                return dict(dec)
        return {"type": "user_message", "content": txt}
    return dict(raw) if isinstance(raw, Mapping) else None


class TaskInbox:
    """Async-safe FIFO steering inbox fed locally, via Redis, or from DB."""

    def __init__(
        self,
        task_id: _cm.TaskId | str,
        *,
        message_repo: MessageRepoPort | None = None,
        redis_client: Any = None,
        pubsub: ControlPubSubPort | None = None,
        initial_seen_ids: Sequence[str] = (),
        poll_interval_s: float = 0.05,
    ) -> None:
        self.task_id = str(task_id)
        self._repo, self._redis, self._pubsub = message_repo, redis_client, pubsub
        self._poll_s = max(0.005, float(poll_interval_s))
        self._queue: deque[SteeringMessage] = deque()
        self._seen: set[str] = {str(x) for x in initial_seen_ids}
        self._wakeup, self._sub, self._stopped = asyncio.Event(), False, False
        self._task: asyncio.Task[None] | None = None

    @property
    def pending_count(self) -> int:
        return len(self._queue)

    def mark_seen(self, message_ids: Sequence[str]) -> None:
        """Record initial message IDs so they are never re-injected."""
        self._seen.update(str(m) for m in message_ids)

    def push(
        self,
        content: str,
        *,
        message_id: str | None = None,
        created_at: datetime | None = None,
        attachments: Sequence[AttachmentRef] = (),
        source: Literal["local", "redis", "db"] = "local",
        priority: _Prio = "normal",
    ) -> SteeringMessage | None:
        """Enqueue a user steering message in strict FIFO order without duplicates."""
        if not (text := content.strip()):
            return None
        mid = str(message_id or _cm.new_message_id())
        if mid in self._seen:
            return None
        self._seen.add(mid)
        ts, atts = created_at or _cm.utc_now(), tuple(attachments)
        msg = SteeringMessage(mid, self.task_id, text, ts, source, atts, priority)
        self._queue.append(msg)
        self._wakeup.set()
        return msg

    async def sync_from_repo(self) -> int:
        """Load unseen user messages from MessageRepository chronologically."""
        if self._repo is None:
            return 0
        added, push = 0, self.push
        for row in await self._repo.list_for_task(self.task_id):
            mid = str(getattr(row, "id", ""))
            role = str(getattr(row, "role", Role.user.value))
            if role != Role.user.value or not mid or mid in self._seen:
                continue
            txt = _extract_text(getattr(row, "content", ""))
            raw_a = getattr(row, "attachments", ()) or ()
            at = [AttachmentRef.model_validate(a) for a in raw_a]
            ts = getattr(row, "created_at", None) or _cm.utc_now()
            m = push(txt, message_id=mid, created_at=ts, attachments=at, source="db")
            added += int(m is not None)
        return added

    async def _ensure_sub(self) -> Any:
        if self._pubsub is None:
            if self._redis is None:
                raise ValueError("TaskInbox requires redis_client or pubsub")
            self._pubsub = self._redis.pubsub()
        if not self._sub:
            await self._pubsub.subscribe(control_channel(self.task_id))
            self._sub = True
        return self._pubsub

    async def poll_once(self, *, wait_s: float | None = None) -> int:
        """Poll Redis control channel once and enqueue arrived steering messages."""
        ps = await self._ensure_sub()
        w = self._poll_s if wait_s is None else wait_s
        raw = await ps.get_message(ignore_subscribe_messages=True, timeout=w)
        pl = _parse_frame(raw) if raw is not None else None
        if pl is None or pl.get("type") not in {None, "user_message", "steer"}:
            return 0
        c, mid = pl.get("content"), pl.get("message_id")
        if isinstance(c, str) and c.strip():
            pr: _Prio = "interrupt" if pl.get("interrupt") else "normal"
            m_id = str(mid) if mid else None
            m = self.push(c, message_id=m_id, source="redis", priority=pr)
            return int(m is not None)
        return await self.sync_from_repo()

    async def start_listener(self) -> None:
        """Start background Redis control-channel listener."""
        await self._ensure_sub()
        if self._task is not None and not self._task.done():
            return
        self._stopped = False

        async def _loop() -> None:
            while not self._stopped:
                try:
                    await self.poll_once(wait_s=self._poll_s)
                except Exception as exc:
                    logger.warning("Inbox listener error %s: %s", self.task_id, exc)
                    await asyncio.sleep(self._poll_s)

        self._task = asyncio.create_task(_loop())

    async def stop_listener(self) -> None:
        """Stop listener and release Pub/Sub subscription cleanly."""
        self._stopped, t, self._task = True, self._task, None
        if t is not None and not t.done():
            t.cancel()
            await asyncio.gather(t, return_exceptions=True)
        if (ps := self._pubsub) is not None:
            with contextlib.suppress(Exception):
                if self._sub:
                    await ps.unsubscribe(control_channel(self.task_id))
                await (getattr(ps, "aclose", None) or ps.close)()
            self._sub = False

    def drain(self) -> list[SteeringMessage]:
        """Pop all queued steering messages in strict FIFO order."""
        items = list(self._queue)
        self._queue.clear()
        self._wakeup.clear()
        return items

    async def wait_for_message(self, *, timeout_s: float | None = None) -> bool:
        """Wait until a steering message arrives or timeout expires."""
        if not self._queue:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wakeup.wait(), timeout=timeout_s)
        return bool(self._queue)

    def inject_into_state(self, st: AgentRuntimeState) -> _InjectRes:
        """Drain queued messages and append them sequentially to AgentRuntimeState."""
        if not (drained := self.drain()):
            return st, []
        ns = st.model_copy(deep=True)
        ns.pending_ask = None
        if ns.status == TaskStatus.waiting_user:
            ns.status = TaskStatus.running
        ns.messages.extend(m.to_llm_message() for m in drained)
        return ns, drained


__all__ = (
    "ControlPubSubPort MessageRepoPort SteeringMessage TaskInbox control_channel"
).split()
