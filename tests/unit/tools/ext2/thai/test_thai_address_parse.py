"""Unit tests for packages.tools.ext2.thai.thai_address_parse."""

from __future__ import annotations

from packages.tools.base import ToolContext
from packages.tools.ext2.thai.thai_address_parse import (
    ThaiAddressParseArgs,
    ThaiAddressParseTool,
)


async def test_thai_address_parse_tool() -> None:
    tool = ThaiAddressParseTool()
    ctx = ToolContext(task_id="t1")
    res = await tool.run(
        ThaiAddressParseArgs(address="100 ถ.สีลม แขวงสีลม เขตบางรัก กทม. 10500"),
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["hierarchy_valid"] is True
    assert res.output["components"]["postal_code"] == "10500"
