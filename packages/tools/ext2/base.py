"""Base class, decorator, and risk-policy verification for ext2 tools.

Callers: All generated ext2 tools, ext2 loader, and scripts/check_tools_ext2.py.
Constraints: Imports only packages.contracts and packages.tools; <= 300 LOC.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, ClassVar

from pydantic import BaseModel

from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.schema_utils import build_tool_spec


class RiskPolicyError(ValueError):
    """Raised when a tool's declared risk or read_only flag violates policy."""


@dataclass(frozen=True, slots=True)
class RiskPolicyEntry:
    """Expected risk and optional read_only constraint for a named tool."""

    risk: RiskLevel
    read_only: bool | None = None


def validate_risk_policy(
    name: str,
    risk: RiskLevel,
    read_only: bool,
    expected_table: Mapping[str, RiskPolicyEntry | RiskLevel] | None = None,
) -> None:
    """Verify tool risk/read_only against invariant rules and an expected table."""
    if read_only and risk == RiskLevel.high:
        raise RiskPolicyError(
            f"Tool {name!r} cannot be both read_only=True and risk='high'"
        )
    if expected_table is None or name not in expected_table:
        return
    expected = expected_table[name]
    if isinstance(expected, RiskLevel):
        expected_risk = expected
        expected_ro: bool | None = None
    else:
        expected_risk = expected.risk
        expected_ro = expected.read_only
    if risk != expected_risk:
        raise RiskPolicyError(
            f"Tool {name!r} declared risk={risk.value!r}, "
            f"expected {expected_risk.value!r}"
        )
    if expected_ro is not None and read_only != expected_ro:
        raise RiskPolicyError(
            f"Tool {name!r} declared read_only={read_only}, expected {expected_ro}"
        )


class _EmptyArgs(BaseModel):
    """Default empty argument schema for parameterless ext2 tools."""


class Ext2Tool(Tool):
    """Ergonomic base class for single-file ext2 tools."""

    tool_name: ClassVar[str] = ""
    tool_description: ClassVar[str] = ""
    tool_risk: ClassVar[RiskLevel] = RiskLevel.low
    tool_read_only: ClassVar[bool] = False
    tool_timeout_s: ClassVar[int] = 60
    tool_category: ClassVar[str] = "general"
    expected_risk_table: ClassVar[Mapping[str, RiskPolicyEntry | RiskLevel] | None] = (
        None
    )

    def __init__(self) -> None:
        if not self.tool_name.strip():
            raise ValueError(f"{type(self).__name__} must define non-empty tool_name")
        if not self.tool_description.strip():
            raise ValueError(
                f"{type(self).__name__} must define non-empty tool_description"
            )
        validate_risk_policy(
            self.tool_name,
            self.tool_risk,
            self.tool_read_only,
            self.expected_risk_table,
        )

    def spec(self) -> ToolSpec:
        """Build canonical ToolSpec from class attributes and args_model."""
        model = self.args_model or self.args_schema or _EmptyArgs
        return build_tool_spec(
            name=self.tool_name,
            description=self.tool_description,
            args_model=model,
            risk=self.tool_risk,
            timeout_s=self.tool_timeout_s,
            read_only=self.tool_read_only,
        )

    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:
        """Override execute() or run() in subclasses to implement tool behavior."""
        raise NotImplementedError(f"{type(self).__name__} must implement execute()")

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        """Dispatch tool execution to execute()."""
        return await self.execute(args, ctx)


HandlerFn = Callable[[Any, ToolContext], Awaitable[ToolResult]]


def ext2_tool(
    *,
    name: str,
    description: str,
    args_model: type[BaseModel] | None = None,
    risk: RiskLevel = RiskLevel.low,
    read_only: bool = False,
    timeout_s: int = 60,
    category: str = "general",
    expected_risk_table: Mapping[str, RiskPolicyEntry | RiskLevel] | None = None,
) -> Callable[[HandlerFn], type[Ext2Tool]]:
    """Decorator turning an async handler function into an Ext2Tool subclass."""
    validate_risk_policy(name, risk, read_only, expected_risk_table)

    def _decorator(fn: HandlerFn) -> type[Ext2Tool]:
        class _DecoratedExt2Tool(Ext2Tool):
            tool_name = name
            tool_description = description
            tool_risk = risk
            tool_read_only = read_only
            tool_timeout_s = timeout_s
            tool_category = category
            args_schema = args_model

            async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:
                return await fn(args, ctx)

        _DecoratedExt2Tool.__name__ = fn.__name__
        _DecoratedExt2Tool.__qualname__ = fn.__qualname__
        _DecoratedExt2Tool.__doc__ = fn.__doc__ or description
        return _DecoratedExt2Tool

    return _decorator


__all__ = [
    "Ext2Tool",
    "HandlerFn",
    "RiskPolicyEntry",
    "RiskPolicyError",
    "ext2_tool",
    "validate_risk_policy",
]
