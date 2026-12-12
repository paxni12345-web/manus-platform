"""Toolset catalog assembling registered tools filtered by mode, role, and flags.

Callers: Worker runtime, agent_core subagent manager, and toolset unit tests.
Constraints: Imports concrete tool modules lazily/gracefully until all tools land.
"""

from __future__ import annotations

import importlib
import inspect
import logging
from collections.abc import Iterable
from types import ModuleType
from typing import Final

from packages.config.feature_flags import FeatureFlags
from packages.contracts.task import TaskMode
from packages.contracts.tool import ToolSpec
from packages.tools.base import Tool
from packages.tools.permissions import (
    ToolRole,
    allowed_tool_names,
    filter_tools,
)
from packages.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

BUILTIN_TOOL_MODULES: Final[tuple[tuple[str, str], ...]] = (
    ("shell_exec", "packages.tools.shell_exec.tool"),
    ("shell_view", "packages.tools.shell_view.tool"),
    ("shell_kill", "packages.tools.shell_kill.tool"),
    ("shell_write_stdin", "packages.tools.shell_write_stdin.tool"),
    ("file_read", "packages.tools.file_read.tool"),
    ("file_write", "packages.tools.file_write.tool"),
    ("file_edit", "packages.tools.file_edit.tool"),
    ("file_search", "packages.tools.file_search.tool"),
    ("file_list", "packages.tools.file_list.tool"),
    ("web_search", "packages.tools.web_search.tool"),
    ("web_fetch", "packages.tools.web_fetch.tool"),
    ("browser_navigate", "packages.tools.browser_navigate.tool"),
    ("browser_view", "packages.tools.browser_view.tool"),
    ("browser_click", "packages.tools.browser_click.tool"),
    ("browser_type", "packages.tools.browser_type.tool"),
    ("browser_scroll", "packages.tools.browser_scroll.tool"),
    ("browser_press_key", "packages.tools.browser_press_key.tool"),
    ("browser_console", "packages.tools.browser_console.tool"),
    ("python_exec", "packages.tools.python_exec.tool"),
    ("expose_port", "packages.tools.expose_port.tool"),
    ("deploy_site", "packages.tools.deploy_site.tool"),
    ("todo_update", "packages.tools.todo_update.tool"),
    ("ask_user", "packages.tools.ask_user.tool"),
    ("notify_user", "packages.tools.notify_user.tool"),
    ("spawn_subagent", "packages.tools.spawn_subagent.tool"),
    ("finish", "packages.tools.finish.tool"),
    ("docx_create", "packages.tools.docx_create.tool"),
    ("xlsx_create", "packages.tools.xlsx_create.tool"),
    ("pdf_create", "packages.tools.pdf_create.tool"),
    ("pptx_create", "packages.tools.pptx_create.tool"),
    ("chart_create", "packages.tools.chart_create.tool"),
    ("data_profile", "packages.tools.data_profile.tool"),
    ("file_convert", "packages.tools.file_convert.tool"),
    ("sql_query", "packages.tools.sql_query.tool"),
    ("memory_save", "packages.tools.memory_save.tool"),
    ("memory_search", "packages.tools.memory_search.tool"),
    ("memory_forget", "packages.tools.memory_forget.tool"),
    ("knowledge_search", "packages.tools.knowledge_search.tool"),
    ("schedule_create", "packages.tools.schedule_create.tool"),
    ("schedule_list", "packages.tools.schedule_list.tool"),
    ("schedule_cancel", "packages.tools.schedule_cancel.tool"),
    ("email_send", "packages.tools.email_send.tool"),
    ("request_takeover", "packages.tools.request_takeover.tool"),
    ("image_generate", "packages.tools.image_generate.tool"),
    ("image_edit", "packages.tools.image_edit.tool"),
    ("ocr_extract", "packages.tools.ocr_extract.tool"),
    ("audio_transcribe", "packages.tools.audio_transcribe.tool"),
    ("tts_speak", "packages.tools.tts_speak.tool"),
    ("video_compose", "packages.tools.video_compose.tool"),
    ("browser_download_wait", "packages.tools.browser_download_wait.tool"),
    ("browser_drag", "packages.tools.browser_drag.tool"),
    ("browser_hover", "packages.tools.browser_hover.tool"),
    ("browser_screenshot_full", "packages.tools.browser_screenshot_full.tool"),
    ("browser_select_option", "packages.tools.browser_select_option.tool"),
    ("browser_tabs", "packages.tools.browser_tabs.tool"),
    ("browser_upload_file", "packages.tools.browser_upload_file.tool"),
)


def _is_optional_missing_tool(exc: ModuleNotFoundError, module_path: str) -> bool:
    missing = exc.name or ""
    if not missing:
        return False
    return module_path == missing or module_path.startswith(f"{missing}.")


def _instantiate_from_module(module: ModuleType) -> Tool | None:
    factory = getattr(module, "build_tool", None)
    if callable(factory):
        built = factory()
        if isinstance(built, Tool):
            return built

    instance = getattr(module, "TOOL", None) or getattr(module, "tool", None)
    if isinstance(instance, Tool):
        return instance

    tool_cls = getattr(module, "TOOL_CLASS", None)
    if (
        isinstance(tool_cls, type)
        and issubclass(tool_cls, Tool)
        and not inspect.isabstract(tool_cls)
    ):
        return tool_cls()

    for _, obj in inspect.getmembers(module, inspect.isclass):
        if (
            obj.__module__ == module.__name__
            and issubclass(obj, Tool)
            and obj is not Tool
            and not inspect.isabstract(obj)
        ):
            return obj()
    return None


def discover_tool_specs(names: Iterable[str] | None = None) -> dict[str, ToolSpec]:
    """Load canonical ToolSpec definitions from built-in packages/tools/*/schema.py."""
    name_filter = set(names) if names is not None else None
    specs: dict[str, ToolSpec] = {}
    for tool_name, module_path in BUILTIN_TOOL_MODULES:
        if name_filter is not None and tool_name not in name_filter:
            continue
        schema_mod_path = module_path.rsplit(".", 1)[0] + ".schema"
        try:
            mod = importlib.import_module(schema_mod_path)
        except ModuleNotFoundError as exc:
            if _is_optional_missing_tool(exc, schema_mod_path):
                continue
            raise
        spec = getattr(mod, "TOOL_SPEC", None)
        if spec is None and callable(builder := getattr(mod, "build_tool_spec", None)):
            spec = builder()
        if isinstance(spec, ToolSpec):
            specs[spec.name] = spec
    return specs


def discover_builtin_tools(*, names: Iterable[str] | None = None) -> list[Tool]:
    """Import implemented built-in Tool classes, skipping pending modules."""
    name_filter = set(names) if names is not None else None
    tools: list[Tool] = []
    for tool_name, module_path in BUILTIN_TOOL_MODULES:
        if name_filter is not None and tool_name not in name_filter:
            continue
        try:
            mod = importlib.import_module(module_path)
        except ModuleNotFoundError as exc:
            if _is_optional_missing_tool(exc, module_path):
                logger.debug("Skipping pending tool module %s", module_path)
                continue
            raise
        tool = _instantiate_from_module(mod)
        if tool is not None:
            tools.append(tool)
    return tools


def list_toolset_names(
    mode: TaskMode | str = TaskMode.fast,
    role: ToolRole | str = ToolRole.default,
    flags: FeatureFlags | None = None,
    *,
    subagent_depth: int = 0,
    explicit_allowlist: Iterable[str] | None = None,
) -> list[str]:
    """Return ordered tool names permitted for the given mode, role, and flags."""
    allowed = allowed_tool_names(
        mode=mode,
        role=role,
        flags=flags,
        subagent_depth=subagent_depth,
        explicit_allowlist=explicit_allowlist,
    )
    return [name for name, _ in BUILTIN_TOOL_MODULES if name in allowed]


def build_toolset(
    mode: TaskMode | str = TaskMode.fast,
    role: ToolRole | str = ToolRole.default,
    flags: FeatureFlags | None = None,
    *,
    tools: Iterable[Tool] | None = None,
    extra_tools: Iterable[Tool] = (),
    registry: ToolRegistry | None = None,
    subagent_depth: int = 0,
    explicit_allowlist: Iterable[str] | None = None,
) -> ToolRegistry:
    """Assemble and return a ToolRegistry filtered by mode, role, and feature flags."""
    allowed = allowed_tool_names(
        mode=mode,
        role=role,
        flags=flags,
        subagent_depth=subagent_depth,
        explicit_allowlist=explicit_allowlist,
    )
    candidate_tools = (
        list(tools) if tools is not None else discover_builtin_tools(names=allowed)
    )
    candidate_tools.extend(extra_tools)
    filtered = filter_tools(
        candidate_tools,
        mode=mode,
        role=role,
        flags=flags,
        subagent_depth=subagent_depth,
        explicit_allowlist=explicit_allowlist,
    )
    target = registry if registry is not None else ToolRegistry()
    target.register_many(filtered)
    return target


__all__ = [
    "BUILTIN_TOOL_MODULES",
    "build_toolset",
    "discover_builtin_tools",
    "discover_tool_specs",
    "list_toolset_names",
]
