"""Public webhook ingress router for external messaging channels.

Callers: apps.api.app_factory and webhook unit tests.
Constraints: Verifies signature headers BEFORE reading large bodies or dispatching.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from apps.api.deps import _state_attr
from packages.channels.adapters.discord.adapter import DiscordAdapter
from packages.channels.adapters.line_oa.adapter import LineOaAdapter
from packages.channels.adapters.telegram.adapter import TelegramAdapter
from packages.channels.adapters.web_widget.adapter import WebWidgetAdapter
from packages.channels.base import ChannelAdapter, WebhookRequest
from packages.channels.registry import ChannelRegistry
from packages.channels.webhook_router import handle_fast_webhook
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/channels", tags=["channel-webhooks"])

MAX_WEBHOOK_BODY_BYTES = 1024 * 1024

_SIGNATURE_HEADERS: dict[ChannelKind, tuple[str, ...]] = {
    ChannelKind.line_oa: ("x-line-signature",),
    ChannelKind.telegram: ("x-telegram-bot-api-secret-token",),
    ChannelKind.discord: ("x-signature-ed25519", "x-signature-timestamp"),
    ChannelKind.web_widget: ("x-widget-signature", "x-widget-timestamp"),
}


def _default_registry() -> ChannelRegistry:
    reg = ChannelRegistry()
    reg.register_adapter(LineOaAdapter())
    reg.register_adapter(TelegramAdapter())
    reg.register_adapter(DiscordAdapter())
    reg.register_adapter(WebWidgetAdapter())
    return reg


def _get_registry(request: Request) -> ChannelRegistry:
    reg = _state_attr(request, "channel_registry")
    if isinstance(reg, ChannelRegistry):
        return reg
    created = _default_registry()
    if getattr(request, "app", None) is not None:
        request.app.state.channel_registry = created
    return created


def _get_secret(request: Request, channel: ChannelKind) -> str:
    secrets_map = _state_attr(request, "channel_webhook_secrets")
    if isinstance(secrets_map, dict):
        return str(secrets_map.get(channel.value, ""))
    return ""


async def _default_enqueue(webhook_req: WebhookRequest, org_id: str) -> None:
    _ = (webhook_req, org_id)


@router.post("/{channel}/webhook")
async def receive_channel_webhook(
    channel: ChannelKind,
    request: Request,
) -> dict[str, Any]:
    """Receive external channel webhook; verify signature before reading large body."""
    required_headers = _SIGNATURE_HEADERS[channel]
    for hdr in required_headers:
        if not request.headers.get(hdr):
            raise AppError(
                ErrorCode.TRIGGER_SIGNATURE_INVALID,
                f"Missing required signature header {hdr}.",
            )

    content_len = request.headers.get("content-length")
    if content_len is not None:
        try:
            if int(content_len) > MAX_WEBHOOK_BODY_BYTES:
                raise AppError(
                    ErrorCode.MEMORY_LIMIT_EXCEEDED,
                    "Webhook payload exceeds maximum allowed size.",
                )
        except ValueError:
            pass

    body = await request.body()
    if len(body) > MAX_WEBHOOK_BODY_BYTES:
        raise AppError(
            ErrorCode.MEMORY_LIMIT_EXCEEDED,
            "Webhook payload exceeds maximum allowed size.",
        )

    registry = _get_registry(request)
    adapter: ChannelAdapter = registry.get_adapter(channel)
    secret = _get_secret(request, channel)
    webhook_req = WebhookRequest(
        channel=channel,
        headers=dict(request.headers),
        body=body,
        remote_ip=request.client.host if request.client else "",
    )
    if not adapter.verify(webhook_req, secret=secret):
        raise AppError(
            ErrorCode.TRIGGER_SIGNATURE_INVALID,
            f"Invalid webhook signature for {channel.value}.",
        )

    enqueue = _state_attr(request, "channel_enqueue") or _default_enqueue
    ack = await handle_fast_webhook(
        webhook_req,
        registry=registry,
        secret=secret,
        enqueue=enqueue,
    )
    return {"status": ack.status, "channel": ack.channel, "queued": ack.queued}


__all__ = ["MAX_WEBHOOK_BODY_BYTES", "router"]
