"""Unit tests for packages/tools/pptx_create/tool.py."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.pptx_create import PptxCreateArgs, PptxCreateTool


@pytest.mark.asyncio
async def test_pptx_create_builds_deck_and_reports_overflow(tmp_path: Path) -> None:
    tool = PptxCreateTool()
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    args = PptxCreateArgs.model_validate(
        {
            "path": "decks/review.pptx",
            "spec": {
                "title": "Review",
                "slides": [
                    {"layout": "title", "title": "Review", "subtitle": "Q4"},
                    {
                        "layout": "bullets",
                        "title": "Overflowing",
                        "font_size_pt": 12,
                        "bullets": [f"Bullet {i} " + ("word " * 55) for i in range(10)],
                    },
                ],
            },
        }
    )
    res = await tool.run(args, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["slide_count"] == 2
    warnings = res.output["warnings"]
    assert any("TEXT_OVERFLOW" in w for w in warnings)
    assert any("FONT_TOO_SMALL" in w for w in warnings)

    out_file = tmp_path / "decks/review.pptx"
    with zipfile.ZipFile(out_file, "r") as zf:
        assert "ppt/slides/slide1.xml" in zf.namelist()
        assert "ppt/slides/slide2.xml" in zf.namelist()
