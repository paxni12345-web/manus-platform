"""Unit tests for ext2 tool `thai_calendar_convert`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.utility.thai_calendar_convert import (
    ThaiCalendarConvertArgs,
    ThaiCalendarConvertTool,
)


async def test_thai_calendar_convert_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ThaiCalendarConvertTool()
    spec = tool.spec()
    assert spec.name == "thai_calendar_convert"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ThaiCalendarConvertArgs
    res = await tool.run(
        args_cls(
            expression="2 + 3 * 4", start_date="2026-01-01", end_date="2026-01-10"
        ),
        ctx,
    )
    assert res.ok is True
