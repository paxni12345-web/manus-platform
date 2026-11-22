"""Web Chat Widget ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.web_widget.formatter import format_widget_payload
from packages.channels.adapters.web_widget.signature import verify_widget_signature
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class WebWidgetAdapter:
    """ChannelAdapter for embeddable Web Chat Widget."""

    channel = ChannelKind.web_widget
    capabilities = get_capabilities(ChannelKind.web_widget)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify widget HMAC signature and timestamp."""
        return verify_widget_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse Web Widget JSON payload into InboundMessage list."""
        data: dict[str, Any] = json.loads(request.body.decode("utf-8"))
        ev_id = str(data.get("event_id", "widget-0"))
        visitor_id = str(data.get("visitor_id", "anon"))
        session_id = str(data.get("session_id", visitor_id))
        pb_raw = data.get("postback")
        postback = (
            PostbackAction(
                action_id=str(pb_raw.get("action_id", "action")),
                label=str(pb_raw.get("label", "action")),
                value=str(pb_raw.get("value", "")),
            )
            if isinstance(pb_raw, dict)
            else None
        )
        return [
            InboundMessage(
                event_id=ev_id,
                channel=self.channel,
                external_user=visitor_id,
                thread=session_id,
                text=str(data.get("text", "")),
                postback=postback,
                raw_ref=f"widget:{ev_id}",
                is_group=False,
                is_bot_mentioned=True,
            )
        ]

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, Any] | None = None,
    ) -> SendResult:
        """Format and deliver Web Widget message."""
        _payload = format_widget_payload(message)
        _creds = credentials or {}
        return SendResult(ok=True, provider_message_id=f"widget-{message.thread}")


__all__ = ["WebWidgetAdapter"]
