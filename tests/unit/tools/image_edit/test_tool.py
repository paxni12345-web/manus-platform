"""Unit tests for packages/tools/image_edit/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.image_edit import ImageEditArgs, ImageEditTool


class _FakeEditProvider:
    async def edit(
        self,
        image_bytes: bytes,
        instruction: str,
        *,
        mask_bytes: bytes | None = None,
    ) -> bytes:
        return b"EDITED:" + image_bytes


@pytest.mark.asyncio
async def test_image_edit_writes_new_file_without_overwriting_original(
    tmp_path: Path,
) -> None:
    orig = tmp_path / "photo.png"
    orig.write_bytes(b"ORIGINAL")

    tool = ImageEditTool(provider=_FakeEditProvider())
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    res = await tool.run(
        ImageEditArgs(path="photo.png", instruction="remove background"), ctx
    )
    assert res.ok is True
    assert orig.read_bytes() == b"ORIGINAL"
    edited = tmp_path / "photo_edited.png"
    assert edited.is_file()
    assert edited.read_bytes() == b"EDITED:ORIGINAL"
