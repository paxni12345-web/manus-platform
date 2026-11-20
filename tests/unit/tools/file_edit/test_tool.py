"""Unit tests for the file_edit tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests zero-match error+hint, ambiguous error+hint, replace_all + diff.
"""

from __future__ import annotations

from pathlib import Path

import httpx

from packages.contracts.common import new_step_id, new_task_id
from packages.contracts.errors import ErrorCode
from packages.sandbox.client import ToolServerClient
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import ToolContext
from packages.tools.file_edit import TOOL, FileEditArgs
from packages.tools.sandbox_binding import SandboxBinding


async def test_file_edit_not_found_ambiguous_and_replace_all(
    tmp_path: Path,
) -> None:
    src = tmp_path / "module.py"
    src.write_text("value = 'old'\nkeep = 1\nvalue = 'old'\n", encoding="utf-8")

    app = create_toolserver_app(ToolServerConfig(workspace_root=tmp_path))
    client = ToolServerClient(
        "http://toolserver",
        transport=httpx.ASGITransport(app=app),
        max_retries=0,
    )
    task_id = new_task_id()
    binding = SandboxBinding.from_client(client, task_id, workspace_dir=tmp_path)
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
    )
    try:
        missing_file = await TOOL.run(
            FileEditArgs(path="absent.py", old="a", new="b"), ctx
        )
        assert missing_file.ok is False
        assert missing_file.error is not None
        assert missing_file.error.code == ErrorCode.NOT_FOUND_FILE

        no_match = await TOOL.run(
            FileEditArgs(path="module.py", old="nonexistent_token", new="x"),
            ctx,
        )
        assert no_match.ok is False
        assert no_match.error is not None
        assert no_match.error.code == ErrorCode.VALIDATION_ERROR
        assert no_match.error.hint is not None

        ambiguous = await TOOL.run(
            FileEditArgs(
                path="module.py",
                old="value = 'old'",
                new="value = 'new'",
                replace_all=False,
            ),
            ctx,
        )
        assert ambiguous.ok is False
        assert ambiguous.error is not None
        assert ambiguous.error.code == ErrorCode.VALIDATION_ERROR
        assert ambiguous.error.hint is not None
        assert "replace_all=True" in ambiguous.error.hint

        unique = await TOOL.run(
            FileEditArgs(path="module.py", old="keep = 1", new="keep = 2"), ctx
        )
        assert unique.ok is True
        assert isinstance(unique.output, dict)
        assert unique.output["replacements"] == 1
        assert "-keep = 1" in str(unique.output["diff"])
        assert "+keep = 2" in str(unique.output["diff"])

        rep_all = await TOOL.run(
            FileEditArgs(
                path="module.py",
                old="value = 'old'",
                new="value = 'new'",
                replace_all=True,
            ),
            ctx,
        )
        assert rep_all.ok is True
        assert isinstance(rep_all.output, dict)
        assert rep_all.output["replacements"] == 2
        assert src.read_text(encoding="utf-8") == (
            "value = 'new'\nkeep = 2\nvalue = 'new'\n"
        )
    finally:
        await client.aclose()
