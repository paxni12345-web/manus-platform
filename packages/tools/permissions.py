"""Mode, role, and FeatureFlags permission matrix filtering exposed toolsets.

Callers: catalog.build_toolset, agent_core subagent manager, and tool dispatchers.
Constraints: Subagents (researcher/reviewer) never get deploy_site or spawn_subagent.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from typing import Final

from packages.config.feature_flags import TOOL_FEATURE_FLAGS, FeatureFlags
from packages.config.limits import MAX_SUBAGENT_DEPTH
from packages.contracts.task import TaskMode
from packages.tools.base import Tool
from packages.tools.errors import PolicyDenied


class ToolRole(StrEnum):
    """Execution role determining which subset of tools an agent may invoke."""

    default = "default"
    main = "main"
    primary = "primary"
    executor = "executor"
    planner = "planner"
    researcher = "researcher"
    coder = "coder"
    reviewer = "reviewer"
    verifier = "verifier"


ALL_TOOL_NAMES: Final[frozenset[str]] = frozenset(
    (
        "shell_exec shell_view shell_kill shell_write_stdin "
        "file_read file_write file_edit file_search file_list "
        "web_search web_fetch "
        "browser_navigate browser_view browser_click browser_type "
        "browser_scroll browser_press_key browser_console "
        "python_exec expose_port deploy_site "
        "todo_update ask_user notify_user spawn_subagent finish"
    ).split()
)

RESEARCHER_TOOL_NAMES: Final[frozenset[str]] = frozenset(
    (
        "web_search web_fetch browser_navigate browser_view browser_scroll "
        "file_read file_search file_list file_write"
    ).split()
)

CODER_TOOL_NAMES: Final[frozenset[str]] = frozenset(
    (
        "shell_exec shell_view shell_kill shell_write_stdin "
        "file_read file_write file_edit file_search file_list "
        "python_exec expose_port browser_navigate browser_view browser_console"
    ).split()
)

REVIEWER_TOOL_NAMES: Final[frozenset[str]] = frozenset(
    (
        "file_read file_search file_list shell_exec shell_view shell_kill "
        "python_exec web_fetch browser_navigate browser_view browser_console"
    ).split()
)

PLANNER_TOOL_NAMES: Final[frozenset[str]] = frozenset(
    "file_read file_search file_list web_search web_fetch todo_update".split()
)

MAIN_ROLES: Final[frozenset[ToolRole]] = frozenset(
    {ToolRole.default, ToolRole.main, ToolRole.primary, ToolRole.executor}
)

ROLE_TOOL_MATRIX: Final[dict[ToolRole, frozenset[str]]] = {
    ToolRole.default: ALL_TOOL_NAMES,
    ToolRole.main: ALL_TOOL_NAMES,
    ToolRole.primary: ALL_TOOL_NAMES,
    ToolRole.executor: ALL_TOOL_NAMES,
    ToolRole.planner: PLANNER_TOOL_NAMES,
    ToolRole.researcher: RESEARCHER_TOOL_NAMES,
    ToolRole.coder: CODER_TOOL_NAMES,
    ToolRole.reviewer: REVIEWER_TOOL_NAMES,
    ToolRole.verifier: REVIEWER_TOOL_NAMES,
}


def normalize_role(role: ToolRole | str | None) -> ToolRole:
    """Parse role string/enum into canonical ToolRole or raise ValueError."""
    if role is None:
        return ToolRole.default
    if isinstance(role, ToolRole):
        return role
    cleaned = role.strip().lower()
    if not cleaned:
        return ToolRole.default
    try:
        return ToolRole(cleaned)
    except ValueError as exc:
        valid = ", ".join(r.value for r in ToolRole)
        raise ValueError(f"Unknown tool role {role!r}; valid roles: {valid}") from exc


def normalize_mode(mode: TaskMode | str | None) -> TaskMode:
    """Parse mode string/enum into canonical TaskMode (defaults to fast)."""
    if mode is None:
        return TaskMode.fast
    return mode if isinstance(mode, TaskMode) else TaskMode(mode.strip().lower())


_CONNECTOR_PREFIXES: Final[tuple[str, ...]] = (
    "gmail_",
    "gcal_",
    "gdrive_",
    "slack_",
    "gh_",
    "notion_",
    "line_",
)


def is_tool_allowed(
    tool_name: str,
    *,
    mode: TaskMode | str = TaskMode.fast,
    role: ToolRole | str | None = ToolRole.default,
    flags: FeatureFlags | None = None,
    subagent_depth: int = 0,
    explicit_allowlist: Iterable[str] | None = None,
) -> bool:
    """Return True if tool_name is allowed for mode, role, depth, and flags."""
    resolved_mode = normalize_mode(mode)
    resolved_role = normalize_role(role)
    resolved_flags = flags if flags is not None else FeatureFlags()

    if explicit_allowlist is not None and tool_name not in set(explicit_allowlist):
        return False

    if tool_name.startswith("mcp_"):
        return resolved_role in MAIN_ROLES and bool(
            getattr(resolved_flags, "ext_mcp", False)
        )
    if tool_name.startswith(_CONNECTOR_PREFIXES):
        return resolved_role in MAIN_ROLES and bool(
            getattr(resolved_flags, "ext_connectors", False)
        )
    if (flag := TOOL_FEATURE_FLAGS.get(tool_name)) and flag.startswith(
        ("ext_", "ext2_")
    ):
        return resolved_role in MAIN_ROLES and resolved_flags.is_tool_enabled(
            tool_name, mode=resolved_mode
        )

    if tool_name not in ROLE_TOOL_MATRIX[resolved_role]:
        return False
    if tool_name == "spawn_subagent" and (
        resolved_mode == TaskMode.fast
        or resolved_role not in MAIN_ROLES
        or subagent_depth >= MAX_SUBAGENT_DEPTH
    ):
        return False

    if tool_name.startswith("browser_"):
        return resolved_flags.is_enabled("browser", mode=resolved_mode)
    return resolved_flags.is_tool_enabled(tool_name, mode=resolved_mode)


def allowed_tool_names(
    *,
    mode: TaskMode | str = TaskMode.fast,
    role: ToolRole | str | None = ToolRole.default,
    flags: FeatureFlags | None = None,
    subagent_depth: int = 0,
    candidate_names: Iterable[str] | None = None,
    explicit_allowlist: Iterable[str] | None = None,
) -> frozenset[str]:
    """Return frozenset of tool names permitted for mode, role, depth, and flags."""
    resolved_mode = normalize_mode(mode)
    resolved_role = normalize_role(role)
    resolved_flags = flags if flags is not None else FeatureFlags()
    if candidate_names is not None:
        pool = set(candidate_names)
    else:
        pool = set(ROLE_TOOL_MATRIX[resolved_role])
        if resolved_role in MAIN_ROLES:
            pool.update(
                name
                for name, flag in TOOL_FEATURE_FLAGS.items()
                if flag.startswith(("ext_", "ext2_"))
                and resolved_flags.is_enabled(flag, mode=resolved_mode)
            )
    allow_set = set(explicit_allowlist) if explicit_allowlist is not None else None
    return frozenset(
        name
        for name in pool
        if is_tool_allowed(
            name,
            mode=resolved_mode,
            role=resolved_role,
            flags=resolved_flags,
            subagent_depth=subagent_depth,
            explicit_allowlist=allow_set,
        )
    )


def filter_tools(
    tools: Iterable[Tool],
    *,
    mode: TaskMode | str = TaskMode.fast,
    role: ToolRole | str | None = ToolRole.default,
    flags: FeatureFlags | None = None,
    subagent_depth: int = 0,
    explicit_allowlist: Iterable[str] | None = None,
) -> list[Tool]:
    """Filter Tool objects preserving order per mode, role, depth, and flags."""
    resolved_mode = normalize_mode(mode)
    resolved_role = normalize_role(role)
    resolved_flags = flags if flags is not None else FeatureFlags()
    allow_set = set(explicit_allowlist) if explicit_allowlist is not None else None
    return [
        tool
        for tool in tools
        if is_tool_allowed(
            tool.name,
            mode=resolved_mode,
            role=resolved_role,
            flags=resolved_flags,
            subagent_depth=subagent_depth,
            explicit_allowlist=allow_set,
        )
    ]


def require_tool_allowed(
    tool_name: str,
    *,
    mode: TaskMode | str = TaskMode.fast,
    role: ToolRole | str | None = ToolRole.default,
    flags: FeatureFlags | None = None,
    subagent_depth: int = 0,
    explicit_allowlist: Iterable[str] | None = None,
) -> None:
    """Verify permission for tool_name or raise PolicyDenied."""
    if not is_tool_allowed(
        tool_name,
        mode=mode,
        role=role,
        flags=flags,
        subagent_depth=subagent_depth,
        explicit_allowlist=explicit_allowlist,
    ):
        raise PolicyDenied(
            f"Tool {tool_name!r} is not permitted for role={role!r}, mode={mode!r}.",
            policy="tool_permissions",
            hint="Use only tools available in the current agent toolset.",
        )


__all__ = [
    "ALL_TOOL_NAMES",
    "CODER_TOOL_NAMES",
    "MAIN_ROLES",
    "PLANNER_TOOL_NAMES",
    "RESEARCHER_TOOL_NAMES",
    "REVIEWER_TOOL_NAMES",
    "ROLE_TOOL_MATRIX",
    "ToolRole",
    "allowed_tool_names",
    "filter_tools",
    "is_tool_allowed",
    "normalize_mode",
    "normalize_role",
    "require_tool_allowed",
]
