"""Unit tests for packages/tools/chart_create/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.chart_create import ChartCreateArgs, ChartCreateTool


@pytest.mark.asyncio
async def test_chart_create_renders_svg_and_rejects_bad_spec(tmp_path: Path) -> None:
    tool = ChartCreateTool()
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    args = ChartCreateArgs.model_validate(
        {
            "path": "charts/sales.svg",
            "format": "svg",
            "spec": {
                "type": "bar",
                "title": "Sales",
                "labels": ["Q1", "Q2"],
                "series": [{"name": "TH", "values": [10, 20]}],
            },
        }
    )
    res = await tool.run(args, ctx)
    assert res.ok is True
    assert (tmp_path / "charts/sales.svg").is_file()

    with pytest.raises(ValidationError):
        ChartCreateArgs.model_validate(
            {
                "path": "charts/bad.png",
                "spec": {
                    "type": "bar",
                    "title": "Bad",
                    "labels": ["Q1", "Q2"],
                    "series": [{"name": "TH", "values": [10]}],
                },
            }
        )
