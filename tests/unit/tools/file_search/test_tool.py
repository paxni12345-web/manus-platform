"""Unit tests for the file_search tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests glob and grep modes, case_sensitive, bad regex, max_results cap.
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
from packages.tools.file_search import TOOL, FileSearchArgs
from packages.tools.sandbox_binding import SandboxBinding


async def test_file_search_glob_grep_bad_regex_and_truncation(
    tmp_path: Path,
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "alpha.py").write_text(
        "def run_task():\n    return 'Hello World'\n", encoding="utf-8"
    )
    (tmp_path / "src" / "Beta.PY").write_text(
        "# HELLO marker\n" + "\n".join(f"match_{i}" for i in range(15)),
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text("hello docs\n", encoding="utf-8")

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
        glob_cs = await TOOL.run(
            FileSearchArgs(pattern="*.py", mode="glob", case_sensitive=True),
            ctx,
        )
        assert glob_cs.ok is True
        assert isinstance(glob_cs.output, dict)
        assert [m["path"] for m in glob_cs.output["matches"]] == ["src/alpha.py"]

        glob_ci = await TOOL.run(
            FileSearchArgs(pattern="*.py", mode="glob", case_sensitive=False),
            ctx,
        )
        assert glob_ci.ok is True
        assert isinstance(glob_ci.output, dict)
        assert len(glob_ci.output["matches"]) == 2

        grep_ci = await TOOL.run(
            FileSearchArgs(pattern="hello", mode="grep", case_sensitive=False),
            ctx,
        )
        assert grep_ci.ok is True
        assert isinstance(grep_ci.output, dict)
        assert grep_ci.output["count"] == 3

        bad_regex = await TOOL.run(
            FileSearchArgs(pattern="[unclosed", mode="grep"), ctx
        )
        assert bad_regex.ok is False
        assert bad_regex.error is not None
        assert bad_regex.error.code == ErrorCode.VALIDATION_ERROR

        overflow = await TOOL.run(
            FileSearchArgs(
                pattern="match_[0-9]+",
                path="src",
                mode="grep",
                max_results=5,
            ),
            ctx,
        )
        assert overflow.ok is True
        assert isinstance(overflow.output, dict)
        assert overflow.output["count"] == 5
        assert overflow.output["truncated"] is True
    finally:
        await client.aclose()
