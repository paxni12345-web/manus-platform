"""Unit tests for packages/skills/read_skill/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.skill import SkillSource
from packages.skills.loader import SkillLoader
from packages.skills.read_skill.schema import ReadSkillArgs
from packages.skills.read_skill.tool import ReadSkillTool
from packages.tools.base import ToolContext


@pytest.mark.asyncio
async def test_read_skill_blocks_path_traversal(tmp_path: Path) -> None:
    skill_dir = tmp_path / "demo-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Demo\n---\n# Body\nHello",
        encoding="utf-8",
    )
    (tmp_path / "secret.txt").write_text("TOP_SECRET", encoding="utf-8")

    loader = SkillLoader()
    loader.load_directory(tmp_path, SkillSource.user)
    tool = ReadSkillTool(loader=loader)

    ok_res = await tool.run(
        ReadSkillArgs(name="demo-skill"), ToolContext(task_id="t-1")
    )
    assert ok_res.ok is True
    assert isinstance(ok_res.output, dict)
    assert "Hello" in ok_res.output["content"]

    bad_res = await tool.run(
        ReadSkillArgs(name="demo-skill", file="../secret.txt"),
        ToolContext(task_id="t-1"),
    )
    assert bad_res.ok is False
