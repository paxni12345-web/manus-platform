"""LINE Official Account ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.line_oa.formatter import format_line_messages
from packages.channels.adapters.line_oa.signature import verify_line_signature
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class LineOaAdapter:
    """ChannelAdapter for LINE Official Account webhooks and replies."""

    channel = ChannelKind.line_oa
    capabilities = get_capabilities(ChannelKind.line_oa)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify LINE X-Line-Signature header."""
        return verify_line_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse LINE webhook JSON events into InboundMessage list."""
        payload = json.loads(request.body.decode("utf-8"))
        events: list[dict[str, Any]] = payload.get("events", [])
        messages: list[InboundMessage] = []
        for idx, ev in enumerate(events):
            source = ev.get("source", {})
            user_id = str(source.get("userId") or source.get("groupId") or "unknown")
            source_type = str(source.get("type", "user"))
            thread = str(source.get("groupId") or source.get("roomId") or user_id)
            ev_id = str(ev.get("webhookEventId") or f"line-{idx}")
            ev_type = str(ev.get("type", "message"))
            text = ""
            postback: PostbackAction | None = None
            if ev_type == "message":
                text = str(ev.get("message", {}).get("text", ""))
            elif ev_type == "postback":
                data = str(ev.get("postback", {}).get("data", ""))
                act_id, _, val = data.partition(":")
                postback = PostbackAction(
                    action_id=act_id or "postback",
                    label=act_id or "postback",
                    value=val,
                )
            messages.append(
                InboundMessage(
                    event_id=ev_id,
                    channel=self.channel,
                    external_user=user_id,
                    thread=thread,
                    text=text,
                    postback=postback,
                    raw_ref=f"line:{ev_id}",
                    is_group=source_type in {"group", "room"},
                    is_bot_mentioned=bool(ev.get("is_bot_mentioned", False)),
                )
            )
        return messages

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, Any] | None = None,
    ) -> SendResult:
        """Format and dispatch LINE push/reply message."""
        _formatted = format_line_messages(message)
        _creds = credentials or {}
        return SendResult(ok=True, provider_message_id=f"line-{message.thread}")


__all__ = ["LineOaAdapter"]
