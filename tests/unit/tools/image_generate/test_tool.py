"""Unit tests for packages/tools/image_generate/tool.py."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from packages.contracts.common import new_task_id
from packages.contracts.errors import ErrorCode
from packages.tools.base import ToolContext
from packages.tools.image_generate import ImageGenerateArgs, ImageGenerateTool
from packages.tools.image_generate.providers.base import GeneratedImage


class _FakeProvider:
    async def generate(
        self,
        prompt: str,
        *,
        size: str = "1024x1024",
        n: int = 1,
        style: str | None = None,
    ) -> list[GeneratedImage]:
        return [GeneratedImage(data=b"\x89PNG-OK") for _ in range(n)]


@pytest.mark.asyncio
async def test_image_generate_moderation_save_and_cost_cap(tmp_path: Path) -> None:
    tool = ImageGenerateTool(
        provider=_FakeProvider(),
        cost_per_image_usd=Decimal("0.10"),
        max_task_cost_usd=Decimal("0.20"),
    )
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)

    blocked = await tool.run(
        ImageGenerateArgs(prompt="deepfake nude of real person"), ctx
    )
    assert blocked.ok is False
    assert blocked.error is not None
    assert blocked.error.code == ErrorCode.TOOL_POLICY_DENIED

    ok_res = await tool.run(
        ImageGenerateArgs(prompt="sunset", n=2, path="imgs/sun.png"), ctx
    )
    assert ok_res.ok is True
    assert (tmp_path / "imgs/sun_1.png").is_file()
    assert (tmp_path / "imgs/sun_2.png").is_file()

    over_budget = await tool.run(ImageGenerateArgs(prompt="another", n=1), ctx)
    assert over_budget.ok is False
    assert over_budget.error is not None
    assert over_budget.error.code == ErrorCode.QUOTA_EXCEEDED
