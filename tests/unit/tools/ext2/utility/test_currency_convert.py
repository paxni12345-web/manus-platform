"""Unit tests for ext2 tool `currency_convert`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.utility.currency_convert import (
    CurrencyConvertArgs,
    CurrencyConvertTool,
)


async def test_currency_convert_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = CurrencyConvertTool()
    spec = tool.spec()
    assert spec.name == "currency_convert"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = CurrencyConvertArgs
    res = await tool.run(
        args_cls(
            expression="2 + 3 * 4", start_date="2026-01-01", end_date="2026-01-10"
        ),
        ctx,
    )
    assert res.ok is True
