"""Dynamic discovery and policy-filtered registration for ext2 tools.

Callers: Tool catalog builders, runtime initialization, and unit tests.
Constraints: Imports only packages.contracts and packages.tools; <= 300 LOC.
"""

from __future__ import annotations

import importlib.util
import inspect
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

from packages.contracts.org import OrgPolicy
from packages.tools.ext2.base import Ext2Tool
from packages.tools.registry import DuplicateToolError, ToolRegistry


@dataclass(frozen=True, slots=True)
class LoaderResult:
    """Summary of ext2 tool discovery and registration."""

    loaded: list[str] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)


def _load_module_from_path(file_path: Path, module_name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module spec from {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def discover_ext2_tools(root_dir: Path) -> list[Ext2Tool]:
    """Scan root_dir recursively for Ext2Tool subclasses and instantiate them."""
    if not root_dir.exists() or not root_dir.is_dir():
        return []
    tools: list[Ext2Tool] = []
    for py_file in sorted(root_dir.rglob("*.py")):
        if py_file.name.startswith("_") or py_file.name.startswith("test_"):
            continue
        if "tests" in py_file.parts:
            continue
        rel_mod = py_file.relative_to(root_dir).with_suffix("")
        mod_name = "ext2_dynamic_" + "_".join(rel_mod.parts)
        module = _load_module_from_path(py_file, mod_name)
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(obj, Ext2Tool)
                and obj is not Ext2Tool
                and obj.__module__ == module.__name__
            ):
                tools.append(obj())
    return tools


def load_ext2_tools(
    tools: Iterable[Ext2Tool],
    registry: ToolRegistry,
    *,
    enabled_categories: set[str] | None = None,
    disabled_categories: set[str] | None = None,
    feature_flags: Mapping[str, bool] | None = None,
    org_policy: OrgPolicy | None = None,
) -> LoaderResult:
    """Filter ext2 tools by category, feature flags, and OrgPolicy, then register."""
    loaded: list[str] = []
    skipped: dict[str, str] = {}
    flags = feature_flags or {}
    disabled = disabled_categories or set()

    for tool in tools:
        category = tool.tool_category
        name = tool.name
        if enabled_categories is not None and category not in enabled_categories:
            skipped[name] = f"category {category!r} not enabled"
            continue
        if category in disabled:
            skipped[name] = f"category {category!r} disabled"
            continue
        cat_flag = f"ext2.{category}"
        tool_flag = f"ext2.{name}"
        if flags.get(cat_flag) is False or flags.get(tool_flag) is False:
            skipped[name] = "disabled by feature flag"
            continue
        if org_policy is not None and not org_policy.is_tool_allowed(name):
            skipped[name] = "denied by org policy"
            continue
        try:
            registry.register(tool)
            loaded.append(name)
        except DuplicateToolError:
            skipped[name] = "duplicate tool name"

    return LoaderResult(loaded=loaded, skipped=skipped)


__all__ = ["LoaderResult", "discover_ext2_tools", "load_ext2_tools"]
