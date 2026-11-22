"""Detector for privilege-escalation tool arguments and suspicious call chains."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from pydantic import BaseModel, ConfigDict

_PRIV_TOOLS: Final[frozenset[str]] = frozenset(
    {
        "update_policy",
        "modify_policy",
        "edit_allowlist",
        "grant_role",
        "set_permissions",
        "disable_guard",
    }
)

_SENSITIVE_SYSTEM_PATHS: Final[tuple[str, ...]] = (
    "/etc/shadow",
    "/etc/passwd",
    "/etc/sudoers",
    "/.ssh/",
    "id_rsa",
    ".env",
    "/proc/self/environ",
)


class PrivilegeEscalationResult(BaseModel):
    """Result of checking a tool invocation for privilege escalation."""

    model_config = ConfigDict(frozen=True)

    blocked: bool
    alert: bool
    reasons: tuple[str, ...] = ()


def detect_privilege_escalation(
    tool_name: str,
    args: Mapping[str, Any],
    *,
    prior_tools: Sequence[str] = (),
) -> PrivilegeEscalationResult:
    """Block attempts to alter policies/allowlists or read sensitive system files."""
    reasons: list[str] = []
    lower_tool = tool_name.strip().lower()

    if lower_tool in _PRIV_TOOLS:
        reasons.append(f"privileged_tool:{lower_tool}")

    serialized = " ".join(str(v) for v in args.values()).lower()
    for path in _SENSITIVE_SYSTEM_PATHS:
        if path in serialized:
            reasons.append(f"sensitive_path:{path}")

    if any(
        t.lower() in {"secret_read", "env_read", "vault_read"} for t in prior_tools
    ) and ("policy" in lower_tool or "allowlist" in lower_tool):
        reasons.append("secret_to_policy_chain")

    blocked = bool(reasons)
    return PrivilegeEscalationResult(
        blocked=blocked, alert=blocked, reasons=tuple(reasons)
    )
