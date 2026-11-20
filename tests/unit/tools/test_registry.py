"""Unit tests for `packages.tools.registry`.

Callers: Pytest B09 unit test suite.
Constraints: Tests registration, duplicate rejection, lookup, subset, and specs.
"""

from __future__ import annotations

from typing import Any

import pytest

from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.registry import DuplicateToolError, ToolNotFoundError, ToolRegistry


class _StubTool(Tool):
    def __init__(self, name: str, *, read_only: bool = False) -> None:
        self._spec = ToolSpec(
            name=name,
            description=f"{name} desc",
            json_schema={"type": "object", "properties": {}},
            risk=RiskLevel.low,
            read_only=read_only,
        )

    def spec(self) -> ToolSpec:
        return self._spec

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output=self._spec.name)


def test_registry_register_duplicate_replace_and_lookup() -> None:
    reg = ToolRegistry([_StubTool("alpha", read_only=True), _StubTool("beta")])
    assert reg.names() == ["alpha", "beta"]
    assert "alpha" in reg
    assert len(reg) == 2

    with pytest.raises(DuplicateToolError, match="alpha"):
        reg.register(_StubTool("alpha"))

    replacement = _StubTool("alpha", read_only=False)
    reg.register(replacement, replace=True)
    assert reg.get("alpha") is replacement

    with pytest.raises(ToolNotFoundError, match="missing"):
        reg.get("missing")
    assert reg.find("missing") is None


def test_registry_llm_tools_filter_subset_and_unregister() -> None:
    reg = ToolRegistry(
        [
            _StubTool("read_one", read_only=True),
            _StubTool("write_one", read_only=False),
            _StubTool("read_two", read_only=True),
        ]
    )

    ro_specs = reg.to_llm_tools(read_only_only=True)
    assert [s.name for s in ro_specs] == ["read_one", "read_two"]

    sub = reg.subset(["write_one"])
    assert sub.names() == ["write_one"]

    removed = reg.unregister("write_one")
    assert removed is not None
    assert reg.names() == ["read_one", "read_two"]
    reg.clear()
    assert len(reg) == 0
