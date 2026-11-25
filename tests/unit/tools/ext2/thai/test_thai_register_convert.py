"""Unit tests for packages.tools.ext2.thai.thai_register_convert."""

from __future__ import annotations

from packages.thai.nlp.register import RegisterLevel
from packages.tools.base import ToolContext
from packages.tools.ext2.thai.thai_register_convert import (
    ThaiRegisterConvertArgs,
    ThaiRegisterConvertTool,
)


async def test_thai_register_convert_tool() -> None:
    tool = ThaiRegisterConvertTool()
    ctx = ToolContext(task_id="t1")
    res = await tool.run(
        ThaiRegisterConvertArgs(
            text="ผมขอส่งรายงาน 5 หน้าครับ",
            target=RegisterLevel.formal,
            particle="none",
        ),
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert "5" in res.output["converted_text"]
    assert "ครับ" not in res.output["converted_text"]
