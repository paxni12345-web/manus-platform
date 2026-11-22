"""Bidirectional mapping between external channel threads and internal tasks.

Callers: Gateway and channel_worker.
Constraints: Subsequent messages in the same thread resume the same task_id.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from packages.contracts.channels import ChannelKind


@dataclass(slots=True)
class SessionMap:
    """Maps (channel, thread) <-> task_id for continuous conversations."""

    _thread_to_task: dict[tuple[ChannelKind, str], str] = field(default_factory=dict)
    _task_to_thread: dict[str, tuple[ChannelKind, str]] = field(default_factory=dict)

    def bind(self, channel: ChannelKind, thread: str, task_id: str) -> None:
        """Bind a channel thread to a task_id."""
        key = (channel, thread)
        old_task = self._thread_to_task.get(key)
        if old_task is not None and old_task != task_id:
            self._task_to_thread.pop(old_task, None)
        self._thread_to_task[key] = task_id
        self._task_to_thread[task_id] = key

    def get_task(self, channel: ChannelKind, thread: str) -> str | None:
        """Return active task_id for (channel, thread), if any."""
        return self._thread_to_task.get((channel, thread))

    def get_thread(self, task_id: str) -> tuple[ChannelKind, str] | None:
        """Return (channel, thread) for a task_id, if bound."""
        return self._task_to_thread.get(task_id)

    def reset_thread(self, channel: ChannelKind, thread: str) -> str | None:
        """Unbind thread (e.g. on /new) and return previous task_id if any."""
        task_id = self._thread_to_task.pop((channel, thread), None)
        if task_id is not None:
            self._task_to_thread.pop(task_id, None)
        return task_id


__all__ = ["SessionMap"]
