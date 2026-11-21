"""Unit tests for packages/skills/list_skills/tool.py."""

from __future__ import annotations

import pytest

from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillManifest, SkillPermissions, SkillSource
from packages.skills.list_skills.schema import ListSkillsArgs
from packages.skills.list_skills.tool import ListSkillsTool
from packages.skills.loader import SkillLoader
from packages.tools.base import ToolContext


@pytest.mark.asyncio
async def test_list_skills_filters_by_org_policy() -> None:
    loader = SkillLoader()
    sha = "a" * 64
    loader.registry.register(
        SkillManifest(
            name="pdf-helper",
            description="PDF formatting helper",
            permissions=SkillPermissions(tools=["pdf_create"]),
            sha256=sha,
        ),
        SkillSource.builtin,
    )
    loader.registry.register(
        SkillManifest(
            name="blocked-net",
            description="Requires blocked network",
            permissions=SkillPermissions(network=["evil.example"]),
            sha256=sha,
        ),
        SkillSource.user,
    )

    policy = OrgPolicy(allowed_tools=["pdf_create"], allowed_domains=[])
    tool = ListSkillsTool(loader=loader, policy=policy)
    res = await tool.run(ListSkillsArgs(query="pdf"), ToolContext(task_id="t-1"))
    assert res.ok is True
    assert isinstance(res.output, dict)
    names = [item["name"] for item in res.output["skills"]]
    assert names == ["pdf-helper"]
