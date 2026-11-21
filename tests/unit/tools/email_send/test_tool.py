"""Unit tests for packages/tools/email_send/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.email_send import MAX_RECIPIENTS, EmailSendArgs, EmailSendTool


class _FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def send_email(
        self,
        *,
        to: list[str],
        subject: str,
        body: str,
        attachment_paths: list[Path],
    ) -> dict[str, Any]:
        self.sent.append({"to": to, "subject": subject, "body": body})
        return {"message_id": "msg-123"}


@pytest.mark.asyncio
async def test_email_send_requires_approval_and_enforces_recipient_limit() -> None:
    sender = _FakeEmailSender()
    tool = EmailSendTool()

    unapproved_ctx = ToolContext(
        task_id=new_task_id(),
        extra={"email_sender": sender, "approved": False},
    )
    args = EmailSendArgs(
        to=["alice@example.com"],
        subject="Weekly Update",
        body="Everything is on track.",
    )
    res_wait = await tool.run(args, unapproved_ctx)
    assert res_wait.ok is True
    assert res_wait.pause_signal is not None
    assert res_wait.pause_signal.reason == "approval_required"
    assert sender.sent == []

    approved_ctx = ToolContext(
        task_id=new_task_id(),
        extra={"email_sender": sender, "approved": True},
    )
    res_sent = await tool.run(args, approved_ctx)
    assert res_sent.ok is True
    assert len(sender.sent) == 1

    too_many = [f"u{i}@example.com" for i in range(MAX_RECIPIENTS + 1)]
    with pytest.raises(ValidationError):
        EmailSendArgs(to=too_many, subject="Spam", body="No")
