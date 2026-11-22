"""Throttled progress update publisher for external channels.

Callers: channel_worker and gateway.
Constraints: Prevents message spam by enforcing min_interval_s between updates.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from packages.channels.capabilities import get_capabilities
from packages.contracts.channels import ChannelKind


@dataclass(frozen=True, slots=True)
class ProgressUpdate:
    """Normalized progress update emitted to an external channel."""

    channel: ChannelKind
    thread: str
    text: str
    edit_message_id: str | None = None


@dataclass(slots=True)
class StreamingUpdateThrottler:
    """Rate-limits progress updates per (channel, thread) and reuses message IDs."""

    min_interval_s: float = 2.0
    _last_sent_ts: dict[tuple[ChannelKind, str], float] = field(default_factory=dict)
    _last_msg_id: dict[tuple[ChannelKind, str], str] = field(default_factory=dict)

    def should_emit(
        self,
        channel: ChannelKind,
        thread: str,
        *,
        force: bool = False,
        now_ts: float | None = None,
    ) -> bool:
        """Return True if enough time elapsed since last update (or force=True)."""
        if force:
            return True
        now = time.monotonic() if now_ts is None else now_ts
        last = self._last_sent_ts.get((channel, thread))
        if last is None:
            return True
        return (now - last) >= self.min_interval_s

    def prepare_update(
        self,
        channel: ChannelKind,
        thread: str,
        text: str,
        *,
        force: bool = False,
        now_ts: float | None = None,
    ) -> ProgressUpdate | None:
        """Return ProgressUpdate if not throttled, else None."""
        now = time.monotonic() if now_ts is None else now_ts
        if not self.should_emit(channel, thread, force=force, now_ts=now):
            return None
        self._last_sent_ts[(channel, thread)] = now
        caps = get_capabilities(channel)
        edit_id = (
            self._last_msg_id.get((channel, thread))
            if caps.supports_edit_message
            else None
        )
        return ProgressUpdate(
            channel=channel,
            thread=thread,
            text=text,
            edit_message_id=edit_id,
        )

    def record_message_id(
        self, channel: ChannelKind, thread: str, message_id: str
    ) -> None:
        """Remember provider message_id for future in-place edits."""
        self._last_msg_id[(channel, thread)] = message_id


__all__ = ["ProgressUpdate", "StreamingUpdateThrottler"]
