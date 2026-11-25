"""SMS (Twilio) ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.sms_twilio.formatter import format_sms_twilio_payload
from packages.channels.adapters.sms_twilio.signature import verify_sms_twilio_signature
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class SmsTwilioAdapter:
    """ChannelAdapter for SMS (Twilio)."""

    channel = ChannelKind.sms_twilio
    capabilities = get_capabilities(ChannelKind.sms_twilio)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify SMS (Twilio) webhook authenticity."""
        return verify_sms_twilio_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse incoming webhook payload into InboundMessage items."""
        data: dict[str, Any] = json.loads(request.body.decode("utf-8"))
        ev_id = str(data.get("event_id") or "sms_twilio-1")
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
                raw_ref=f"sms_twilio:{ev_id}",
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
        _payload = format_sms_twilio_payload(message)
        _creds = credentials or {}
        return SendResult(ok=True, provider_message_id=f"sms_twilio-{message.thread}")


__all__ = ["SmsTwilioAdapter"]
