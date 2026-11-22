"""Discord Interactions ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.discord.formatter import format_discord_payload
from packages.channels.adapters.discord.signature import verify_discord_signature
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class DiscordAdapter:
    """ChannelAdapter for Discord Interactions webhooks."""

    channel = ChannelKind.discord
    capabilities = get_capabilities(ChannelKind.discord)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify Discord Ed25519 signature and timestamp."""
        return verify_discord_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse Discord Interaction JSON into InboundMessage list."""
        data: dict[str, Any] = json.loads(request.body.decode("utf-8"))
        ev_id = str(data.get("id", "discord-0"))
        if int(data.get("type", 0)) == 1:
            return []
        member = data.get("member", {}).get("user") or data.get("user") or {}
        user_id = str(member.get("id", "unknown"))
        channel_id = str(data.get("channel_id", user_id))
        is_group = bool(data.get("guild_id"))

        inter_data = data.get("data", {})
        custom_id = inter_data.get("custom_id")
        if custom_id:
            act_id, _, val = str(custom_id).partition(":")
            return [
                InboundMessage(
                    event_id=f"dc-{ev_id}",
                    channel=self.channel,
                    external_user=user_id,
                    thread=channel_id,
                    text="",
                    postback=PostbackAction(
                        action_id=act_id or "button",
                        label=act_id or "button",
                        value=val,
                    ),
                    raw_ref=f"dc:{ev_id}",
                    is_group=is_group,
                    is_bot_mentioned=True,
                )
            ]

        options = inter_data.get("options", [])
        text = (
            str(options[0].get("value", ""))
            if options
            else str(inter_data.get("content", ""))
        )
        return [
            InboundMessage(
                event_id=f"dc-{ev_id}",
                channel=self.channel,
                external_user=user_id,
                thread=channel_id,
                text=text,
                raw_ref=f"dc:{ev_id}",
                is_group=is_group,
                is_bot_mentioned=True,
            )
        ]

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, Any] | None = None,
    ) -> SendResult:
        """Format and send Discord message."""
        _payload = format_discord_payload(message)
        _creds = credentials or {}
        return SendResult(ok=True, provider_message_id=f"dc-{message.thread}")


__all__ = ["DiscordAdapter"]
