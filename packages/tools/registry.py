"""Tool registry managing named Tool registration, duplicate guards, and specs.

Callers: catalog.build_toolset, ToolExecutor, and agent runtime tool dispatchers.
Constraints: Rejects duplicate tool names unless explicit replace=True is passed.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolSpec
from packages.tools.base import Tool
from packages.tools.errors import ToolExecutionError


class DuplicateToolError(ValueError):
    """Raised when attempting to register a tool name that is already registered."""

    def __init__(self, name: str) -> None:
        self.tool_name = name
        super().__init__(f"Duplicate tool registration rejected: {name!r}")


class ToolNotFoundError(ToolExecutionError, LookupError):
    """Raised when looking up an unregistered tool name."""

    def __init__(self, name: str) -> None:
        self.tool_name = name
        super().__init__(
            ErrorCode.VALIDATION_ERROR,
            f"Unknown tool: {name!r}",
            hint="Select a tool name present in the active toolset.",
            details={"tool": name},
            retryable=False,
        )


class ToolRegistry:
    """Ordered registry mapping unique tool names to concrete Tool instances."""

    def __init__(self, tools: Iterable[Tool] = ()) -> None:
        self._tools: dict[str, Tool] = {}
        self.register_many(tools)

    def register(self, tool: Tool, *, replace: bool = False) -> Tool:
        """Register a tool by its ToolSpec.name, rejecting duplicates by default."""
        spec = tool.spec()
        name = spec.name.strip()
        if not name:
            raise ValueError("Registered tool must declare a non-empty spec().name")
        if name in self._tools and not replace:
            raise DuplicateToolError(name)
        self._tools[name] = tool
        return tool

    def register_many(self, tools: Iterable[Tool], *, replace: bool = False) -> None:
        """Register every tool in an iterable sequentially."""
        for tool in tools:
            self.register(tool, replace=replace)

    def unregister(self, name: str) -> Tool | None:
        """Remove and return a registered tool by name if present."""
        return self._tools.pop(name, None)

    def unregister_prefix(self, prefix: str) -> int:
        """Remove all registered tools whose names start with prefix."""
        targets = [name for name in self._tools if name.startswith(prefix)]
        for name in targets:
            self._tools.pop(name, None)
        return len(targets)

    def get(self, name: str) -> Tool:
        """Return registered Tool by name or raise ToolNotFoundError."""
        tool = self._tools.get(name)
        if tool is None:
            raise ToolNotFoundError(name)
        return tool

    def find(self, name: str) -> Tool | None:
        """Return registered Tool by name or None when absent."""
        return self._tools.get(name)

    def names(self) -> list[str]:
        """Return registered tool names in deterministic registration order."""
        return list(self._tools.keys())

    def list_tools(self) -> list[Tool]:
        """Return registered Tool instances in registration order."""
        return list(self._tools.values())

    def specs(
        self,
        *,
        names: Iterable[str] | None = None,
        read_only_only: bool = False,
    ) -> list[ToolSpec]:
        """Build canonical ToolSpec list for LLM requests, optionally filtered."""
        allowed = set(names) if names is not None else None
        result: list[ToolSpec] = []
        for tool_name, tool in self._tools.items():
            if allowed is not None and tool_name not in allowed:
                continue
            spec = tool.spec()
            if read_only_only and not spec.read_only:
                continue
            result.append(spec)
        return result

    def to_llm_tools(
        self,
        *,
        names: Iterable[str] | None = None,
        read_only_only: bool = False,
    ) -> list[ToolSpec]:
        """Alias returning ToolSpec definitions formatted for LLMRequest.tools."""
        return self.specs(names=names, read_only_only=read_only_only)

    def subset(self, allowed_names: Iterable[str]) -> ToolRegistry:
        """Return a new ToolRegistry containing only tools whose names are allowed."""
        allowed = set(allowed_names)
        return ToolRegistry(
            tool for name, tool in self._tools.items() if name in allowed
        )

    def clear(self) -> None:
        """Remove all registered tools from this registry."""
        self._tools.clear()

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and name in self._tools

    def __len__(self) -> int:
        return len(self._tools)

    def __iter__(self) -> Iterator[Tool]:
        return iter(self._tools.values())


_DEFAULT_REGISTRY = ToolRegistry()


def get_default_registry() -> ToolRegistry:
    """Return the process-wide default ToolRegistry instance."""
    return _DEFAULT_REGISTRY


__all__ = [
    "DuplicateToolError",
    "ToolNotFoundError",
    "ToolRegistry",
    "get_default_registry",
]
