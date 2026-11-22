"""Unit tests for StreamingUpdateThrottler."""

from __future__ import annotations

from packages.channels.streaming_updates import StreamingUpdateThrottler
from packages.contracts.channels import ChannelKind


def test_streaming_updates_throttles_spam_and_reuses_message_id() -> None:
    throttler = StreamingUpdateThrottler(min_interval_s=2.0)

    u1 = throttler.prepare_update(ChannelKind.telegram, "chat_1", "Step 1", now_ts=10.0)
    assert u1 is not None
    throttler.record_message_id(ChannelKind.telegram, "chat_1", "msg_42")

    # Within 2s -> throttled
    assert (
        throttler.prepare_update(ChannelKind.telegram, "chat_1", "Step 2", now_ts=10.5)
        is None
    )

    # After 2s -> emitted with edit_message_id
    u2 = throttler.prepare_update(ChannelKind.telegram, "chat_1", "Step 3", now_ts=13.0)
    assert u2 is not None
    assert u2.edit_message_id == "msg_42"
