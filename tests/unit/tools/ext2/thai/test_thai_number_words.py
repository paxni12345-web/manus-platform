"""Unit tests for packages.tools.ext2.thai.thai_number_words."""

from __future__ import annotations

from packages.tools.base import ToolContext
from packages.tools.ext2.thai.thai_number_words import (
    ThaiNumberWordsArgs,
    ThaiNumberWordsTool,
)


async def test_thai_number_words_tool() -> None:
    tool = ThaiNumberWordsTool()
    ctx = ToolContext(task_id="t1")
    res = await tool.run(ThaiNumberWordsArgs(value="1200.50", mode="baht_text"), ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["words"] == "หนึ่งพันสองร้อยบาทห้าสิบสตางค์"
