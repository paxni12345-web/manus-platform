"""Unit tests for InboundMessage/OutboundMessage round-trip and LLM prompt safety."""

from __future__ import annotations

from packages.channels.messages import (
    ChannelAttachment,
    InboundMessage,
    OutboundBlock,
    OutboundMessage,
)
from packages.contracts.channels import ChannelKind


def test_messages_round_trip_and_raw_ref_excluded_from_llm() -> None:
    msg = InboundMessage(
        event_id="evt_1",
        channel=ChannelKind.telegram,
        external_user="12345",
        thread="chat_1",
        text="Hello agent",
        attachments=[
            ChannelAttachment(
                id="att_1",
                filename="report.pdf",
                mime_type="application/pdf",
                size_bytes=1024,
            )
        ],
        raw_ref="secret_raw_payload_id",
    )
    restored = InboundMessage.model_validate(msg.model_dump(mode="json"))
    assert restored.event_id == "evt_1"

    llm_dict = restored.to_llm_prompt_dict()
    assert "raw_ref" not in llm_dict
    assert "external_user" not in llm_dict
    assert llm_dict["text"] == "Hello agent"

    out = OutboundMessage(
        channel=ChannelKind.telegram,
        thread="chat_1",
        blocks=[OutboundBlock(kind="text", text="Done")],
    )
    assert out.plain_text() == "Done"
