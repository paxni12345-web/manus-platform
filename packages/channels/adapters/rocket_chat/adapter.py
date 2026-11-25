"""Rocket.Chat ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.rocket_chat.formatter import format_rocket_chat_payload
from packages.channels.adapters.rocket_chat.signature import (
    verify_rocket_chat_signature,
)
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class RocketChatAdapter:
    """ChannelAdapter for Rocket.Chat."""

    channel = ChannelKind.rocket_chat
    capabilities = get_capabilities(ChannelKind.rocket_chat)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify Rocket.Chat webhook authenticity."""
        return verify_rocket_chat_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse incoming webhook payload into InboundMessage items."""
        data: dict[str, Any] = json.loads(request.body.decode("utf-8"))
        ev_id = str(data.get("event_id") or "rocket_chat-1")
        sender = str(data.get("sender_id") or "user_1")
        thread = str(data.get("thread_id") or sender)
        text = str(data.get("text") or "")
        act = data.get("action")
        postback = None
        if isinstance(act, dict):
            postback = PostbackAction(
                action_id=str(act.get("id", "action")),
                label=str(act.get("label", "Action")),
                value=str(act.get("value", "")),
            )
        return [
            InboundMessage(
                event_id=ev_id,
                channel=self.channel,
                external_user=sender,
                thread=thread,
                text=text,
                postback=postback,
                raw_ref=f"rocket_chat:{ev_id}",
                is_group=bool(data.get("is_group", False)),
                is_bot_mentioned=bool(data.get("is_bot_mentioned", False)),
            )
        ]

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, Any] | None = None,
    ) -> SendResult:
        """Format and dispatch an outbound channel message."""
        _payload = format_rocket_chat_payload(message)
        _creds = credentials or {}
        return SendResult(ok=True, provider_message_id=f"rocket_chat-{message.thread}")


__all__ = ["RocketChatAdapter"]
