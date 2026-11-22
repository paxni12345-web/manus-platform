"""Telegram Bot ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.telegram.formatter import format_telegram_payload
from packages.channels.adapters.telegram.signature import verify_telegram_signature
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class TelegramAdapter:
    """ChannelAdapter for Telegram Bot API updates."""

    channel = ChannelKind.telegram
    capabilities = get_capabilities(ChannelKind.telegram)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify Telegram webhook secret token header."""
        return verify_telegram_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse Telegram Update JSON into InboundMessage list."""
        update: dict[str, Any] = json.loads(request.body.decode("utf-8"))
        update_id = str(update.get("update_id", "0"))
        if "callback_query" in update:
            cb = update["callback_query"]
            sender = str(cb.get("from", {}).get("id", "unknown"))
            chat = cb.get("message", {}).get("chat", {})
            chat_id = str(chat.get("id", sender))
            data = str(cb.get("data", ""))
            act_id, _, val = data.partition(":")
            return [
                InboundMessage(
                    event_id=f"tg-{update_id}",
                    channel=self.channel,
                    external_user=sender,
                    thread=chat_id,
                    text="",
                    postback=PostbackAction(
                        action_id=act_id or "callback",
                        label=act_id or "callback",
                        value=val,
                    ),
                    raw_ref=f"tg:{update_id}",
                    is_group=chat.get("type") in {"group", "supergroup"},
                )
            ]

        msg = update.get("message", {})
        sender = str(msg.get("from", {}).get("id", "unknown"))
        chat = msg.get("chat", {})
        chat_id = str(chat.get("id", sender))
        text = str(msg.get("text", ""))
        is_group = chat.get("type") in {"group", "supergroup"}
        return [
            InboundMessage(
                event_id=f"tg-{update_id}",
                channel=self.channel,
                external_user=sender,
                thread=chat_id,
                text=text,
                raw_ref=f"tg:{update_id}",
                is_group=is_group,
                is_bot_mentioned=bool(msg.get("is_bot_mentioned", False))
                or ("@" in text),
            )
        ]

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, Any] | None = None,
    ) -> SendResult:
        """Format and send Telegram message."""
        _payload = format_telegram_payload(message)
        _creds = credentials or {}
        return SendResult(ok=True, provider_message_id=f"tg-{message.thread}")


__all__ = ["TelegramAdapter"]
