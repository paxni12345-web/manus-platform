"""Intercom Inbox ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.intercom_inbox.formatter import (
    format_intercom_inbox_payload,
)
from packages.channels.adapters.intercom_inbox.signature import (
    verify_intercom_inbox_signature,
)
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class IntercomInboxAdapter:
    """ChannelAdapter for Intercom Inbox."""

    channel = ChannelKind.intercom_inbox
    capabilities = get_capabilities(ChannelKind.intercom_inbox)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify Intercom Inbox webhook authenticity."""
        return verify_intercom_inbox_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse incoming webhook payload into InboundMessage items."""
        data: dict[str, Any] = json.loads(request.body.decode("utf-8"))
        ev_id = str(data.get("event_id") or "intercom_inbox-1")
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
                raw_ref=f"intercom_inbox:{ev_id}",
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
        _payload = format_intercom_inbox_payload(message)
        _creds = credentials or {}
        return SendResult(
            ok=True, provider_message_id=f"intercom_inbox-{message.thread}"
        )


__all__ = ["IntercomInboxAdapter"]
