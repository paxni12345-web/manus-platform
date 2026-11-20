"""Unit tests for packages/tools/deploy_site/tool.py (approval, index.html, URL)."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.errors import ErrorCode
from packages.tools.base import ToolContext
from packages.tools.deploy_site import DeploySiteTool
from packages.tools.errors import NeedsApproval


class _FakeDeployer:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    async def deploy(
        self,
        *,
        task_id: str,
        directory: str,
        site_name: str,
        provider: str,
        index_html: str,
    ) -> str:
        assert "<h1>Hello</h1>" in index_html
        self.calls.append((task_id, directory, provider))
        return f"https://{site_name}.pages.example.com/"


@pytest.mark.asyncio
async def test_deploy_site_requires_explicit_approval(tmp_workspace: Path) -> None:
    """Raises NeedsApproval when ctx.extra['approved'] is not set."""
    tool = DeploySiteTool()
    args = tool.validate_args({"dir": "dist", "name": "Demo Site"})
    ctx = ToolContext(task_id="t_dep1", workspace_dir=tmp_workspace)

    with pytest.raises(NeedsApproval) as exc_info:
        await tool.run(args, ctx)
    assert "deploy_site:dist" in (exc_info.value.action or "")


@pytest.mark.asyncio
async def test_deploy_site_errors_when_index_html_missing(tmp_workspace: Path) -> None:
    """Returns NOT_FOUND_FILE when approved but target dir has no index.html."""
    (tmp_workspace / "dist").mkdir(parents=True, exist_ok=True)
    tool = DeploySiteTool()
    args = tool.validate_args({"dir": "dist", "name": "empty-site"})
    ctx = ToolContext(
        task_id="t_dep2", workspace_dir=tmp_workspace, extra={"approved": True}
    )

    res = await tool.run(args, ctx)
    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.NOT_FOUND_FILE
    assert "index.html" in res.error.message


@pytest.mark.asyncio
async def test_deploy_site_deploys_and_returns_public_url(tmp_workspace: Path) -> None:
    """Uploads static site via server-side deployer and returns public URL."""
    dist = tmp_workspace / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text("<html><h1>Hello</h1></html>", encoding="utf-8")

    deployer = _FakeDeployer()
    tool = DeploySiteTool(deployer=deployer)
    args = tool.validate_args(
        {"dir": "dist", "name": "My Landing", "provider": "netlify"}
    )
    ctx = ToolContext(
        task_id="t_dep3", workspace_dir=tmp_workspace, extra={"approved": True}
    )

    res = await tool.run(args, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["url"] == "https://my-landing.pages.example.com/"
    assert res.output["provider"] == "netlify"
    assert deployer.calls == [("t_dep3", "dist", "netlify")]
