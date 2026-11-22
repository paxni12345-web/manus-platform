"""Contract tests verifying all 4 adapters satisfy ChannelAdapter."""

from __future__ import annotations

import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from packages.channels.adapters import (
    DiscordAdapter,
    LineOaAdapter,
    TelegramAdapter,
    WebWidgetAdapter,
)
from packages.channels.adapters.line_oa.signature import compute_line_signature
from packages.channels.adapters.web_widget.signature import compute_widget_signature
from packages.channels.base import ChannelAdapter, WebhookRequest
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.contracts.channels import ChannelKind


@pytest.mark.asyncio
async def test_all_adapters_pass_shared_contract() -> None:
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes_raw().hex()

    cases: list[tuple[ChannelAdapter, WebhookRequest, str]] = []

    line_body = json.dumps(
        {
            "events": [
                {
                    "type": "message",
                    "webhookEventId": "e1",
                    "source": {"type": "user", "userId": "u1"},
                    "message": {"type": "text", "text": "hi"},
                }
            ]
        }
    ).encode()
    cases.append(
        (
            LineOaAdapter(),
            WebhookRequest(
                channel=ChannelKind.line_oa,
                headers={"X-Line-Signature": compute_line_signature(line_body, "s1")},
                body=line_body,
            ),
            "s1",
        )
    )

    tg_body = json.dumps(
        {
            "update_id": 1,
            "message": {
                "from": {"id": 9},
                "chat": {"id": 9, "type": "private"},
                "text": "hi",
            },
        }
    ).encode()
    cases.append(
        (
            TelegramAdapter(),
            WebhookRequest(
                channel=ChannelKind.telegram,
                headers={"X-Telegram-Bot-Api-Secret-Token": "s2"},
                body=tg_body,
            ),
            "s2",
        )
    )

    dc_body = json.dumps(
        {
            "id": "dc1",
            "type": 2,
            "channel_id": "c1",
            "user": {"id": "u1"},
            "data": {"options": [{"value": "hi"}]},
        }
    ).encode()
    ts = "1700000000"
    cases.append(
        (
            DiscordAdapter(),
            WebhookRequest(
                channel=ChannelKind.discord,
                headers={
                    "X-Signature-Ed25519": priv.sign(ts.encode() + dc_body).hex(),
                    "X-Signature-Timestamp": ts,
                },
                body=dc_body,
                received_at_ts=1700000005.0,
            ),
            pub_hex,
        )
    )

    ww_body = json.dumps(
        {"event_id": "w1", "visitor_id": "v1", "session_id": "s1", "text": "hi"}
    ).encode()
    cases.append(
        (
            WebWidgetAdapter(),
            WebhookRequest(
                channel=ChannelKind.web_widget,
                headers={
                    "X-Widget-Signature": compute_widget_signature(
                        ww_body, secret="s4", timestamp=ts, nonce="n1"
                    ),
                    "X-Widget-Timestamp": ts,
                    "X-Widget-Nonce": "n1",
                },
                body=ww_body,
                received_at_ts=1700000005.0,
            ),
            "s4",
        )
    )

    for adapter, req, secret in cases:
        assert isinstance(adapter, ChannelAdapter)
        assert adapter.verify(req, secret=secret) is True
        parsed = adapter.parse(req)
        assert len(parsed) == 1
        assert parsed[0].text == "hi"
        res = await adapter.send(
            OutboundMessage(
                channel=adapter.channel,
                thread=parsed[0].thread,
                blocks=[OutboundBlock(kind="text", text="ok")],
            )
        )
        assert res.ok is True
