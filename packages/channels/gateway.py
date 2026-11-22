"""ChannelGateway orchestrating verify -> dedupe -> policy -> identity -> task dispatch.

Callers: Webhook router, channel_worker, and API channel endpoints.
Constraints: Never imports agent_core, tools, llm, context, sandbox, or apps.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from packages.channels.base import WebhookRequest
from packages.channels.commands import (
    ChannelCommandKind,
    format_help_text,
    parse_command,
)
from packages.channels.dedupe import EventDeduplicator
from packages.channels.group_policy import evaluate_group_policy
from packages.channels.identity_linking import IdentityLinker
from packages.channels.inbound import sanitize_inbound_message
from packages.channels.messages import InboundMessage, OutboundBlock, OutboundMessage
from packages.channels.metrics import ChannelMetrics
from packages.channels.outbound import OutboundQueue
from packages.channels.rate_limit import ChannelRateLimiter
from packages.channels.registry import ChannelRegistry
from packages.channels.session_map import SessionMap
from packages.contracts.channels import ChannelKind, GroupPolicyMode
from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode

TaskDispatcher = Callable[[str, InboundMessage, str], Awaitable[str | None]]


@dataclass(slots=True)
class GatewayResult:
    """Outcome of processing a webhook request through ChannelGateway."""

    accepted: bool
    processed_events: int = 0
    deduped_events: int = 0
    ignored_events: int = 0
    created_task_ids: list[str] = field(default_factory=list)
    replies: list[OutboundMessage] = field(default_factory=list)


@dataclass(slots=True)
class ChannelGateway:
    """Central gateway coordinating channel adapters, security, and task routing."""

    registry: ChannelRegistry
    dedupe: EventDeduplicator = field(default_factory=EventDeduplicator)
    linker: IdentityLinker = field(default_factory=IdentityLinker)
    sessions: SessionMap = field(default_factory=SessionMap)
    rate_limiter: ChannelRateLimiter = field(default_factory=ChannelRateLimiter)
    outbound: OutboundQueue = field(default_factory=OutboundQueue)
    metrics: ChannelMetrics = field(default_factory=ChannelMetrics)
    task_dispatcher: TaskDispatcher | None = None

    async def handle_webhook(
        self,
        request: WebhookRequest,
        *,
        secret: str,
        org_id: str = "default",
    ) -> GatewayResult:
        """Verify, parse, deduplicate, authorize, and dispatch webhook events."""
        started = time.monotonic()
        adapter = self.registry.get_adapter(request.channel, org_id=org_id)
        if not adapter.verify(request, secret=secret):
            self.metrics.record_failure(request.channel)
            raise AppError(
                ErrorCode.TRIGGER_SIGNATURE_INVALID,
                f"Invalid webhook signature for {request.channel.value}.",
            )

        messages = adapter.parse(request)
        result = GatewayResult(accepted=True)
        org_cfg = self.registry.get_org_config(org_id, request.channel)
        policy_mode = org_cfg.group_policy if org_cfg else GroupPolicyMode.mention_only
        allowed_users = org_cfg.allowed_users if org_cfg else None
        sig_header = (
            request.header("x-signature") or request.header("x-line-signature") or ""
        )

        for raw_msg in messages:
            if not await self.dedupe.mark_if_new(
                request.channel, raw_msg.event_id, signature=sig_header
            ):
                result.deduped_events += 1
                continue

            msg = sanitize_inbound_message(raw_msg)
            gp = evaluate_group_policy(
                msg, mode=policy_mode, allowed_users=allowed_users
            )
            if not gp.allowed:
                result.ignored_events += 1
                continue

            rl = self.rate_limiter.check_and_consume(
                channel=request.channel,
                external_user=msg.external_user,
                org_id=org_id,
            )
            if not rl.allowed:
                result.replies.append(
                    self._reply(request.channel, msg.thread, rl.polite_message)
                )
                continue

            reply = await self._dispatch_message(msg, org_id=org_id, result=result)
            if reply is not None:
                result.replies.append(reply)
            result.processed_events += 1
            elapsed_ms = (time.monotonic() - started) * 1000.0
            self.metrics.record_inbound(request.channel, latency_ms=elapsed_ms)

        return result

    async def _dispatch_message(
        self,
        msg: InboundMessage,
        *,
        org_id: str,
        result: GatewayResult,
    ) -> OutboundMessage | None:
        cmd = parse_command(msg.text)
        if cmd is not None:
            return await self._handle_command(msg, cmd.kind, cmd.arg)

        user_id = self.linker.resolve_user(msg.channel, msg.external_user) or (
            f"anon:{msg.channel.value}:{msg.external_user}"
        )
        task_id = self.sessions.get_task(msg.channel, msg.thread)
        if task_id is None:
            task_id = new_ulid()
            self.sessions.bind(msg.channel, msg.thread, task_id)
            result.created_task_ids.append(task_id)

        if self.task_dispatcher is not None:
            reply_text = await self.task_dispatcher(task_id, msg, user_id)
            if reply_text:
                return self._reply(msg.channel, msg.thread, reply_text)
        return None

    async def _handle_command(
        self,
        msg: InboundMessage,
        kind: ChannelCommandKind,
        arg: str,
    ) -> OutboundMessage:
        if kind is ChannelCommandKind.help:
            return self._reply(msg.channel, msg.thread, format_help_text())
        if kind is ChannelCommandKind.new:
            self.sessions.reset_thread(msg.channel, msg.thread)
            return self._reply(msg.channel, msg.thread, "Started a new session.")
        if kind is ChannelCommandKind.link:
            identity = self.linker.redeem_code(
                code=arg, channel=msg.channel, external_user=msg.external_user
            )
            return self._reply(
                msg.channel, msg.thread, f"Linked to user {identity.user_id}."
            )
        if kind is ChannelCommandKind.unlink:
            removed = self.linker.unlink(msg.channel, msg.external_user)
            text = "Account unlinked." if removed else "No linked account found."
            return self._reply(msg.channel, msg.thread, text)
        if kind is ChannelCommandKind.status:
            tid = self.sessions.get_task(msg.channel, msg.thread)
            text = f"Active task: {tid}" if tid else "No active task in this thread."
            return self._reply(msg.channel, msg.thread, text)
        if kind is ChannelCommandKind.cancel:
            tid = self.sessions.reset_thread(msg.channel, msg.thread)
            text = f"Cancelled task {tid}." if tid else "No active task to cancel."
            return self._reply(msg.channel, msg.thread, text)
        return self._reply(msg.channel, msg.thread, f"Language updated: {arg or 'th'}.")

    @staticmethod
    def _reply(channel: ChannelKind, thread: str, text: str) -> OutboundMessage:
        return OutboundMessage(
            channel=channel,
            thread=thread,
            blocks=[OutboundBlock(kind="text", text=text)],
        )

    async def send_reply(
        self,
        message: OutboundMessage,
        *,
        idempotency_key: str,
        credentials: dict[str, Any] | None = None,
    ) -> bool:
        """Deliver an outbound message via its registered adapter."""
        adapter = self.registry.get_adapter(message.channel)
        res = await self.outbound.deliver(
            adapter,
            message,
            idempotency_key=idempotency_key,
            credentials=credentials,
        )
        self.metrics.record_outbound(message.channel, ok=res.ok)
        return res.ok


__all__ = ["ChannelGateway", "GatewayResult", "TaskDispatcher"]
