"""Unit tests for packages.channels.line_ext.group_room_handler."""

from __future__ import annotations

from packages.channels.line_ext.group_room_handler import evaluate_group_message
from packages.channels.messages import InboundMessage
from packages.contracts.channels import ChannelKind


def test_group_room_handler_drops_unaddressed_chatter() -> None:
    chatter = InboundMessage(
        event_id="ev1",
        channel=ChannelKind.line_oa,
        external_user="U1",
        thread="G1",
        text="กินข้าวหรือยัง",
        is_group=True,
        is_bot_mentioned=False,
    )
    decision = evaluate_group_message(chatter)
    assert decision.should_process is False
    assert decision.should_store is False

    command = InboundMessage(
        event_id="ev2",
        channel=ChannelKind.line_oa,
        external_user="U1",
        thread="G1",
        text="@manus สรุปรายงานวันนี้",
        is_group=True,
        is_bot_mentioned=True,
    )
    ok_decision = evaluate_group_message(command)
    assert ok_decision.should_process is True
    assert ok_decision.should_store is True
    assert ok_decision.stripped_text == "สรุปรายงานวันนี้"
