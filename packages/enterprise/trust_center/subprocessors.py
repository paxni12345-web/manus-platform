"""Subprocessor registry and subscriber change notification engine."""

from __future__ import annotations

import secrets
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Subprocessor(BaseModel):
    """Approved third-party subprocessor handling enterprise data."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    subprocessor_id: str
    name: str
    purpose: str
    region: str
    data_categories: tuple[str, ...] = ()
    added_at: datetime


class SubprocessorChangeNotice(BaseModel):
    """Notification emitted when a subprocessor is added or removed."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    change_id: str
    action: Literal["added", "removed"]
    subprocessor_id: str
    subprocessor_name: str
    timestamp: datetime
    notified_subscribers: tuple[str, ...]


class SubprocessorRegistry:
    """Tracks active subprocessors and notifies subscribers on changes."""

    def __init__(
        self,
        *,
        notify_hook: Callable[[SubprocessorChangeNotice], None] | None = None,
    ) -> None:
        self._subprocessors: dict[str, Subprocessor] = {}
        self._subscribers: list[str] = []
        self._notices: list[SubprocessorChangeNotice] = []
        self._notify_hook = notify_hook

    def subscribe(self, subscriber: str) -> None:
        """Subscribe an email or webhook target to subprocessor change notices."""
        if subscriber not in self._subscribers:
            self._subscribers.append(subscriber)

    def add_subprocessor(
        self,
        subprocessor: Subprocessor,
        *,
        now: datetime | None = None,
    ) -> SubprocessorChangeNotice:
        """Register a subprocessor and notify all subscribed recipients."""
        if subprocessor.subprocessor_id in self._subprocessors:
            raise ValueError(
                f"Subprocessor {subprocessor.subprocessor_id!r} already exists"
            )
        self._subprocessors[subprocessor.subprocessor_id] = subprocessor
        return self._emit_notice("added", subprocessor, now=now)

    def remove_subprocessor(
        self,
        subprocessor_id: str,
        *,
        now: datetime | None = None,
    ) -> SubprocessorChangeNotice:
        """Remove a subprocessor and notify all subscribed recipients."""
        sp = self._subprocessors.pop(subprocessor_id, None)
        if sp is None:
            raise KeyError(f"Unknown subprocessor: {subprocessor_id!r}")
        return self._emit_notice("removed", sp, now=now)

    def list_active(self) -> tuple[Subprocessor, ...]:
        """Return currently active subprocessors."""
        return tuple(self._subprocessors.values())

    @property
    def notices(self) -> tuple[SubprocessorChangeNotice, ...]:
        """Return all emitted subprocessor change notices."""
        return tuple(self._notices)

    def _emit_notice(
        self,
        action: Literal["added", "removed"],
        sp: Subprocessor,
        *,
        now: datetime | None = None,
    ) -> SubprocessorChangeNotice:
        ts = now or datetime.now(UTC)
        notice = SubprocessorChangeNotice(
            change_id=f"spchg_{secrets.token_hex(6)}",
            action=action,
            subprocessor_id=sp.subprocessor_id,
            subprocessor_name=sp.name,
            timestamp=ts,
            notified_subscribers=tuple(self._subscribers),
        )
        self._notices.append(notice)
        if self._notify_hook is not None:
            self._notify_hook(notice)
        return notice
