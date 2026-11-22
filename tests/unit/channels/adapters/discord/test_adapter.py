"""Adapter unit tests for Discord Interactions."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from packages.channels.adapters.discord.adapter import DiscordAdapter
from packages.channels.base import WebhookRequest
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.contracts.channels import ChannelKind

_FIXTURE = (
    Path(__file__).resolve().parents[5]
    / "packages/channels/adapters/discord/fixtures/payloads.json"
)


@pytest.mark.asyncio
async def test_discord_adapter_verify_parse_and_send() -> None:
    adapter = DiscordAdapter()
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes_raw().hex()
    ts = "1700000000"
    body = _FIXTURE.read_bytes()
    sig_hex = priv.sign(ts.encode("utf-8") + body).hex()

    req = WebhookRequest(
        channel=ChannelKind.discord,
        headers={
            "X-Signature-Ed25519": sig_hex,
            "X-Signature-Timestamp": ts,
        },
        body=body,
        received_at_ts=1700000005.0,
    )
    assert adapter.verify(req, secret=pub_hex) is True
    msgs = adapter.parse(req)
    assert len(msgs) == 1
    assert msgs[0].text == "Draft release notes"
    assert msgs[0].is_group is True

    res = await adapter.send(
        OutboundMessage(
            channel=ChannelKind.discord,
            thread="chan_sanitized_1",
            blocks=[OutboundBlock(kind="text", text="Notes ready")],
        )
    )
    assert res.ok is True
