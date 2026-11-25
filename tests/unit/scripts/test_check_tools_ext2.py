"""Unit tests for scripts.check_tools_ext2."""

from __future__ import annotations

from pathlib import Path

from packages.contracts.tool import RiskLevel
from scripts.check_tools_ext2 import check_tools_ext2, main


def _write_tool(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def test_check_tools_ext2_passes_valid_tool_with_test(tmp_path: Path) -> None:
    tools_dir = tmp_path / "ext2"
    tests_dir = tmp_path / "tests"
    _write_tool(
        tools_dir / "cat" / "alpha.py",
        "from __future__ import annotations\n"
        "from typing import Any\n"
        "from packages.contracts.tool import RiskLevel, ToolResult\n"
        "from packages.tools.base import ToolContext\n"
        "from packages.tools.ext2.base import Ext2Tool\n"
        "class AlphaTool(Ext2Tool):\n"
        "    tool_name = 'alpha_tool'\n"
        "    tool_description = 'Valid alpha tool'\n"
        "    tool_risk = RiskLevel.low\n"
        "    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:\n"
        "        return ToolResult(ok=True, output='ok')\n",
    )
    _write_tool(tests_dir / "cat" / "test_alpha.py", "def test_ok() -> None: pass\n")

    report = check_tools_ext2(tools_dir, tests_root=tests_dir)
    assert report.ok is True
    assert report.checked == 1
    assert main(["--root", str(tools_dir), "--tests-root", str(tests_dir)]) == 0


def test_check_tools_ext2_fails_on_missing_test_duplicate_and_risk(
    tmp_path: Path,
) -> None:
    tools_dir = tmp_path / "ext2"
    tests_dir = tmp_path / "tests"
    _write_tool(
        tools_dir / "dup1.py",
        "from __future__ import annotations\n"
        "from typing import Any\n"
        "from packages.contracts.tool import RiskLevel, ToolResult\n"
        "from packages.tools.base import ToolContext\n"
        "from packages.tools.ext2.base import Ext2Tool\n"
        "class DupOne(Ext2Tool):\n"
        "    tool_name = 'dup_name'\n"
        "    tool_description = 'First'\n"
        "    tool_risk = RiskLevel.low\n"
        "    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:\n"
        "        return ToolResult(ok=True, output='ok')\n",
    )
    _write_tool(
        tools_dir / "dup2.py",
        "from __future__ import annotations\n"
        "from typing import Any\n"
        "from packages.contracts.tool import RiskLevel, ToolResult\n"
        "from packages.tools.base import ToolContext\n"
        "from packages.tools.ext2.base import Ext2Tool\n"
        "class DupTwo(Ext2Tool):\n"
        "    tool_name = 'dup_name'\n"
        "    tool_description = 'Second'\n"
        "    tool_risk = RiskLevel.low\n"
        "    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:\n"
        "        return ToolResult(ok=True, output='ok')\n",
    )

    report = check_tools_ext2(
        tools_dir,
        tests_root=tests_dir,
        expected_risk_table={"dup_name": RiskLevel.high},
    )
    assert report.ok is False
    assert any("duplicate tool name" in f for f in report.failures)
    assert any("expected 'high'" in f for f in report.failures)
    assert any("missing unit test" in f for f in report.failures)
    assert main(["--root", str(tools_dir), "--tests-root", str(tests_dir)]) == 1
