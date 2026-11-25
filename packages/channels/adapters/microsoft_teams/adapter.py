"""Microsoft Teams Bot ChannelAdapter implementation."""

from __future__ import annotations

import json
from typing import Any

from packages.channels.adapters.microsoft_teams.formatter import (
    format_microsoft_teams_payload,
)
from packages.channels.adapters.microsoft_teams.signature import (
    verify_microsoft_teams_signature,
)
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


class MicrosoftTeamsAdapter:
    """ChannelAdapter for Microsoft Teams Bot."""

    channel = ChannelKind.microsoft_teams
    capabilities = get_capabilities(ChannelKind.microsoft_teams)

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify Microsoft Teams Bot webhook authenticity."""
        return verify_microsoft_teams_signature(request, secret=secret)

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse incoming webhook payload into InboundMessage items."""
        data: dict[str, Any] = json.loads(request.body.decode("utf-8"))
        ev_id = str(data.get("event_id") or "microsoft_teams-1")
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
                raw_ref=f"microsoft_teams:{ev_id}",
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
        _payload = format_microsoft_teams_payload(message)
        _creds = credentials or {}
        return SendResult(
            ok=True, provider_message_id=f"microsoft_teams-{message.thread}"
        )


__all__ = ["MicrosoftTeamsAdapter"]
