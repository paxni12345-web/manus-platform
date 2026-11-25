"""Unit tests for packages.tools.ext2.thai.promptpay_qr_make."""

from __future__ import annotations

from packages.thai.payments.qr_verify import verify_promptpay_payload
from packages.tools.base import ToolContext
from packages.tools.ext2.thai.promptpay_qr_make import (
    PromptPayQrMakeArgs,
    PromptPayQrMakeTool,
)


async def test_promptpay_qr_make_tool() -> None:
    tool = PromptPayQrMakeTool()
    ctx = ToolContext(task_id="t1")
    res = await tool.run(PromptPayQrMakeArgs(target="0812345678", amount="199.00"), ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["verified"] is True
    assert res.output["display_only"] is True
    assert verify_promptpay_payload(res.output["payload"]).valid is True
