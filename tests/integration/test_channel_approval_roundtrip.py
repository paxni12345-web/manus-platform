"""Integration test: approval prompt with buttons -> authorized click -> resume.

Target: ChannelApprovalManager, ChannelGateway.send_reply.
Constraints: Pure offline; <= 110 LOC.
"""

from __future__ import annotations

import pytest

from packages.channels.adapters.telegram.adapter import TelegramAdapter
from packages.channels.approval_ui import ChannelApprovalManager
from packages.channels.base import SendResult
from packages.channels.gateway import ChannelGateway
from packages.channels.messages import OutboundMessage
from packages.channels.registry import ChannelRegistry
from packages.contracts.channels import ChannelKind


class _MockTelegramAdapter(TelegramAdapter):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[OutboundMessage] = []

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, object] | None = None,
    ) -> SendResult:
        del credentials
        self.sent.append(message)
        return SendResult(ok=True, provider_message_id="tg-msg-1")


@pytest.mark.asyncio
async def test_channel_approval_roundtrip_resumes_task() -> None:
    """Prompt with Approve/Reject buttons is delivered and resolved by owner."""
    adapter = _MockTelegramAdapter()
    registry = ChannelRegistry()
    registry.register_adapter(adapter)
    gateway = ChannelGateway(registry=registry)
    approvals = ChannelApprovalManager(ttl_seconds=300)

    prompt_msg, token = approvals.create_prompt(
        channel=ChannelKind.telegram,
        thread="chat-99",
        approval_id="apr-001",
        user_id="user-owner",
        summary="Approve sending email to client?",
        now_ts=100.0,
    )
    assert [a.action_id for a in prompt_msg.actions] == ["approve", "reject"]

    delivered = await gateway.send_reply(prompt_msg, idempotency_key="apr-001-prompt")
    assert delivered is True
    assert len(adapter.sent) == 1

    approval_id, approved = approvals.resolve_decision(
        token=token,
        acting_user_id="user-owner",
        decision="approve",
        now_ts=110.0,
    )
    assert approval_id == "apr-001"
    assert approved is True
