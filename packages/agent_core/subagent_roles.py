"""Subagent role presets, toolset scoping, workspace caps, and depth guards.

Callers: packages/agent_core/subagent_manager.py, runtime, and unit tests.
Constraints: Depth <= MAX_SUBAGENT_DEPTH; forbids nested spawn/deploy; <250 LOC.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.prompt_builder import (
    format_toolset_summary,
    load_prompt_template,
)
from packages.config.feature_flags import FeatureFlags
from packages.config.limits import MAX_SUBAGENT_DEPTH as MAX_SUBAGENT_DEPTH
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.task import TaskMode
from packages.tools.permissions import ROLE_TOOL_MATRIX, ToolRole, allowed_tool_names

MAX_SUBAGENT_STEPS: Final[int] = 40
SUBAGENT_ALWAYS_FORBIDDEN: Final[frozenset[str]] = frozenset(
    {"deploy_site", "spawn_subagent"}
)
READ_ONLY_FORBIDDEN_TOOLS: Final[frozenset[str]] = (
    SUBAGENT_ALWAYS_FORBIDDEN | frozenset({"file_write", "file_edit"})
)


class WorkspaceIsolation(StrEnum):
    """Workspace access mode assigned to a subagent role."""

    read_only = "read_only"
    shared = "shared"
    isolated = "isolated"


class SubagentDepthError(AppError):
    """Raised when spawning a subagent would exceed MAX_SUBAGENT_DEPTH."""

    def __init__(self, depth: int, max_depth: int) -> None:
        msg = f"Subagent nesting depth {depth} exceeds max allowed depth ({max_depth})."
        super().__init__(
            ErrorCode.TOOL_POLICY_DENIED,
            msg,
            details={"depth": depth, "max_depth": max_depth},
            hint="Complete remaining work directly without deeper delegation.",
            retryable=False,
        )
        self.depth, self.max_depth = depth, max_depth


class SubagentRoleSpec(BaseModel):
    """Immutable specification of a subagent role's tools, prompt, and bounds."""

    model_config = ConfigDict(frozen=True)
    name: str = Field(min_length=1)
    tool_role: ToolRole
    description: str = Field(min_length=1)
    prompt_template: str = Field(min_length=1)
    workspace_isolation: WorkspaceIsolation
    read_only_workspace: bool = False
    default_max_steps: int = Field(default=15, ge=1, le=MAX_SUBAGENT_STEPS)
    max_steps_cap: int = Field(default=30, ge=1, le=MAX_SUBAGENT_STEPS)
    max_budget_usd: Decimal = Field(default=Decimal("0.20"), gt=Decimal("0"))
    max_seconds: int = Field(default=300, gt=0)
    max_depth: int = Field(default=MAX_SUBAGENT_DEPTH, ge=1, le=5)
    allow_spawn_subagent: bool = False

    @property
    def default_tools(self) -> frozenset[str]:
        """Return canonical tool names permitted by ToolRole before filters."""
        base = ROLE_TOOL_MATRIX[self.tool_role] - SUBAGENT_ALWAYS_FORBIDDEN
        return (base - READ_ONLY_FORBIDDEN_TOOLS) if self.read_only_workspace else base


def _role(
    name: str, tr: ToolRole, tmpl: str, iso: WorkspaceIsolation, **kw: Any
) -> SubagentRoleSpec:
    ro = iso == WorkspaceIsolation.read_only
    d: dict[str, Any] = {"name": name, "tool_role": tr, "prompt_template": tmpl}
    d |= {"description": f"Bounded {name} ({iso.value}).", "workspace_isolation": iso}
    return SubagentRoleSpec.model_validate({**d, "read_only_workspace": ro, **kw})


_RO, _SH, _IS = (
    WorkspaceIsolation.read_only,
    WorkspaceIsolation.shared,
    WorkspaceIsolation.isolated,
)
SUBAGENT_ROLES: Final[dict[str, SubagentRoleSpec]] = {
    "researcher": _role(
        "researcher",
        ToolRole.researcher,
        "subagent_researcher",
        _SH,
        default_max_steps=15,
        max_steps_cap=30,
        max_budget_usd=Decimal("0.20"),
    ),
    "coder": _role(
        "coder",
        ToolRole.coder,
        "subagent_coder",
        _IS,
        default_max_steps=25,
        max_steps_cap=MAX_SUBAGENT_STEPS,
        max_budget_usd=Decimal("0.35"),
        max_seconds=600,
    ),
    "reviewer": _role(
        "reviewer",
        ToolRole.reviewer,
        "subagent_reviewer",
        _RO,
        max_steps_cap=25,
        max_budget_usd=Decimal("0.15"),
    ),
    "verifier": _role(
        "verifier",
        ToolRole.verifier,
        "subagent_reviewer",
        _RO,
        max_steps_cap=25,
        max_budget_usd=Decimal("0.15"),
    ),
}
ROLE_ALIASES: Final[dict[str, str]] = {
    "research": "researcher",
    "code": "coder",
    "developer": "coder",
    "review": "reviewer",
    "verify": "verifier",
}


def list_subagent_roles() -> tuple[str, ...]:
    """Return canonical sorted subagent role names."""
    return tuple(sorted(SUBAGENT_ROLES))


def get_subagent_role(role: SubagentRoleSpec | ToolRole | str) -> SubagentRoleSpec:
    """Resolve role name, alias, ToolRole, or SubagentRoleSpec to a preset."""
    if isinstance(role, SubagentRoleSpec):
        return role
    raw = role.value if isinstance(role, ToolRole) else str(role)
    cleaned = raw.strip().lower()
    canonical = ROLE_ALIASES.get(cleaned, cleaned)
    if canonical in SUBAGENT_ROLES:
        return SUBAGENT_ROLES[canonical]
    valid = ", ".join(list_subagent_roles())
    raise ValueError(f"Unknown subagent role {role!r}; valid: {valid}")


def check_subagent_depth(
    current_depth: int, *, max_depth: int = MAX_SUBAGENT_DEPTH
) -> int:
    """Validate and return child depth (current_depth + 1) within max_depth."""
    if current_depth < 0:
        raise ValueError(f"current_depth must be >= 0, got {current_depth}")
    next_depth = current_depth + 1
    if next_depth > max_depth:
        raise SubagentDepthError(next_depth, max_depth)
    return next_depth


def resolve_role_tools(
    role: SubagentRoleSpec | ToolRole | str,
    *,
    mode: TaskMode | str = TaskMode.deep,
    flags: FeatureFlags | None = None,
    explicit_tools: Iterable[str] | None = None,
    candidate_names: Iterable[str] | None = None,
    subagent_depth: int = 1,
) -> frozenset[str]:
    """Compute permitted tool names for a subagent role, mode, depth, and flags."""
    spec = get_subagent_role(role)
    cap = min(spec.max_depth, MAX_SUBAGENT_DEPTH)
    if subagent_depth > cap:
        raise SubagentDepthError(subagent_depth, cap)
    kw: dict[str, Any] = {"mode": mode, "role": spec.tool_role, "flags": flags}
    kw |= {"subagent_depth": subagent_depth, "candidate_names": candidate_names}
    allowed = allowed_tool_names(**kw, explicit_allowlist=explicit_tools)
    forb = (
        READ_ONLY_FORBIDDEN_TOOLS
        if spec.read_only_workspace
        else SUBAGENT_ALWAYS_FORBIDDEN
    )
    if spec.allow_spawn_subagent and subagent_depth < spec.max_depth:
        forb = forb - {"spawn_subagent"}
    return allowed - forb


def resolve_role_workspace(
    role: SubagentRoleSpec | ToolRole | str,
    *,
    parent_workspace: Path | str | None,
    subagent_id: str,
) -> Path | None:
    """Resolve child workspace path according to the role's isolation policy."""
    if parent_workspace is None:
        return None
    spec, base = get_subagent_role(role), Path(parent_workspace)
    if spec.workspace_isolation == WorkspaceIsolation.isolated:
        return base / ".subagents" / subagent_id
    return base


def build_subagent_prompt(
    role: SubagentRoleSpec | ToolRole | str,
    *,
    tools: Iterable[str] | None = None,
    response_language: str = "th",
    workspace_dir: Path | str | None = None,
) -> str:
    """Load the role markdown prompt and append bounded runtime scope metadata."""
    spec = get_subagent_role(role)
    body = load_prompt_template(spec.prompt_template)
    tool_line = format_toolset_summary(
        tools if tools is not None else spec.default_tools
    )
    ws_note = str(workspace_dir) if workspace_dir is not None else "/workspace"
    return (
        f"{body}\n\n## Runtime Scope\n"
        f"- Role: `{spec.name}` (isolation: `{spec.workspace_isolation.value}`, "
        f"read_only={spec.read_only_workspace})\n"
        f"- Response language: `{response_language}`\n"
        f"- Allowed tools: {tool_line}\n"
        f"- Workspace root: `{ws_note}`"
    )


__all__ = (
    "MAX_SUBAGENT_DEPTH MAX_SUBAGENT_STEPS READ_ONLY_FORBIDDEN_TOOLS "
    "ROLE_ALIASES SUBAGENT_ALWAYS_FORBIDDEN SUBAGENT_ROLES SubagentDepthError "
    "SubagentRoleSpec WorkspaceIsolation build_subagent_prompt "
    "check_subagent_depth get_subagent_role list_subagent_roles "
    "resolve_role_tools resolve_role_workspace"
).split()
