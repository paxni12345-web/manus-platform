"""Unit tests for packages/tools/docx_create/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from pydantic import ValidationError

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.docx_create import DocxCreateArgs, DocxCreateTool


@pytest.mark.asyncio
async def test_docx_create_builds_file_and_reports_heading_skip(
    tmp_path: Path,
) -> None:
    tool = DocxCreateTool()
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    args = DocxCreateArgs.model_validate(
        {
            "path": "reports/summary.docx",
            "spec": {
                "title": "Q4 Summary",
                "blocks": [
                    {"type": "heading", "level": 1, "text": "Intro"},
                    {"type": "heading", "level": 3, "text": "Skipped"},
                    {"type": "paragraph", "text": "Body content."},
                ],
            },
        }
    )
    res = await tool.run(args, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert any("HEADING_LEVEL_SKIP" in w for w in res.output["warnings"])
    out_file = tmp_path / "reports/summary.docx"
    assert out_file.is_file()
    opened = Document(str(out_file))
    assert any("Q4 Summary" in p.text for p in opened.paragraphs)


def test_docx_create_rejects_invalid_extension_or_empty_blocks() -> None:
    with pytest.raises(ValidationError, match=r"\.docx"):
        DocxCreateArgs.model_validate(
            {
                "path": "bad.txt",
                "spec": {"blocks": [{"type": "paragraph", "text": "x"}]},
            }
        )
    with pytest.raises(ValidationError):
        DocxCreateArgs.model_validate({"path": "ok.docx", "spec": {"blocks": []}})
