"""Action risk classifier mapping tools and operations to canonical RiskLevels.

Callers: approval_policy, agent_core tool_dispatcher, and security barrel exports.
Constraints: High risk for bulk delete, money, external messages, deploy, accounts.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from enum import StrEnum
from typing import Any, Final

from pydantic import BaseModel

from packages.contracts.tool import RiskLevel


class ActionCategory(StrEnum):
    """High-level risk classification categories for tool and agent actions."""

    read_only = "read_only"
    workspace_mutation = "workspace_mutation"
    sandbox_execution = "sandbox_execution"
    bulk_delete = "bulk_delete"
    financial = "financial"
    external_message = "external_message"
    deploy = "deploy"
    user_account = "user_account"


class RiskAssessment(BaseModel):
    """Classified RiskLevel accompanied by matched category and rationale."""

    risk: RiskLevel
    category: ActionCategory
    reason: str


_TOOL_BASELINE_RISK: Final[dict[str, tuple[RiskLevel, ActionCategory]]] = {
    "shell_view": (RiskLevel.low, ActionCategory.read_only),
    "shell_kill": (RiskLevel.low, ActionCategory.sandbox_execution),
    "file_read": (RiskLevel.low, ActionCategory.read_only),
    "file_search": (RiskLevel.low, ActionCategory.read_only),
    "file_list": (RiskLevel.low, ActionCategory.read_only),
    "web_search": (RiskLevel.low, ActionCategory.read_only),
    "web_fetch": (RiskLevel.low, ActionCategory.read_only),
    "browser_view": (RiskLevel.low, ActionCategory.read_only),
    "browser_navigate": (RiskLevel.low, ActionCategory.read_only),
    "browser_scroll": (RiskLevel.low, ActionCategory.read_only),
    "browser_press_key": (RiskLevel.low, ActionCategory.sandbox_execution),
    "todo_update": (RiskLevel.low, ActionCategory.workspace_mutation),
    "ask_user": (RiskLevel.low, ActionCategory.read_only),
    "notify_user": (RiskLevel.low, ActionCategory.read_only),
    "finish": (RiskLevel.low, ActionCategory.read_only),
    "shell_exec": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "shell_write_stdin": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "file_write": (RiskLevel.medium, ActionCategory.workspace_mutation),
    "file_edit": (RiskLevel.medium, ActionCategory.workspace_mutation),
    "browser_click": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "browser_type": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "browser_console": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "python_exec": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "expose_port": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "spawn_subagent": (RiskLevel.medium, ActionCategory.sandbox_execution),
    "deploy_site": (RiskLevel.high, ActionCategory.deploy),
    "gmail_search": (RiskLevel.low, ActionCategory.read_only),
    "gmail_read": (RiskLevel.low, ActionCategory.read_only),
    "gmail_attachment_download": (RiskLevel.low, ActionCategory.read_only),
    "gmail_draft": (RiskLevel.medium, ActionCategory.external_message),
    "gmail_label": (RiskLevel.medium, ActionCategory.external_message),
    "gmail_send": (RiskLevel.high, ActionCategory.external_message),
    "gcal_list_events": (RiskLevel.low, ActionCategory.read_only),
    "gcal_find_free_time": (RiskLevel.low, ActionCategory.read_only),
    "gcal_create_event": (RiskLevel.medium, ActionCategory.external_message),
    "gcal_update_event": (RiskLevel.medium, ActionCategory.external_message),
    "gcal_delete_event": (RiskLevel.high, ActionCategory.external_message),
    "gdrive_search": (RiskLevel.low, ActionCategory.read_only),
    "gdrive_read": (RiskLevel.low, ActionCategory.read_only),
    "gdrive_upload": (RiskLevel.medium, ActionCategory.external_message),
    "gdrive_move": (RiskLevel.medium, ActionCategory.external_message),
    "gdrive_share": (RiskLevel.high, ActionCategory.external_message),
    "slack_search": (RiskLevel.low, ActionCategory.read_only),
    "slack_read_channel": (RiskLevel.low, ActionCategory.read_only),
    "slack_list_channels": (RiskLevel.low, ActionCategory.read_only),
    "slack_post_message": (RiskLevel.high, ActionCategory.external_message),
    "slack_reply_thread": (RiskLevel.high, ActionCategory.external_message),
    "gh_search_code": (RiskLevel.low, ActionCategory.read_only),
    "gh_read_file": (RiskLevel.low, ActionCategory.read_only),
    "gh_list_issues": (RiskLevel.low, ActionCategory.read_only),
    "gh_list_prs": (RiskLevel.low, ActionCategory.read_only),
    "gh_create_issue": (RiskLevel.medium, ActionCategory.external_message),
    "gh_comment": (RiskLevel.medium, ActionCategory.external_message),
    "gh_create_pr": (RiskLevel.high, ActionCategory.external_message),
    "notion_search": (RiskLevel.low, ActionCategory.read_only),
    "notion_read_page": (RiskLevel.low, ActionCategory.read_only),
    "notion_query_database": (RiskLevel.low, ActionCategory.read_only),
    "notion_create_page": (RiskLevel.medium, ActionCategory.external_message),
    "notion_update_page": (RiskLevel.medium, ActionCategory.external_message),
    "line_get_profile": (RiskLevel.low, ActionCategory.read_only),
    "line_rich_menu_set": (RiskLevel.medium, ActionCategory.external_message),
    "line_push_message": (RiskLevel.high, ActionCategory.external_message),
    "line_reply_message": (RiskLevel.high, ActionCategory.external_message),
}

_HIGH_RISK_CATEGORIES: Final[frozenset[ActionCategory]] = frozenset(
    {
        ActionCategory.bulk_delete,
        ActionCategory.financial,
        ActionCategory.external_message,
        ActionCategory.deploy,
        ActionCategory.user_account,
    }
)

_BULK_DELETE_CMD_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:rm\s+[^\n]*-[^\n]*r|find\s+[^\n]*-delete|shred\b|git\s+clean\s+-[^\n]*f)",
    re.IGNORECASE,
)
_CATEGORY_KEYWORDS: Final[tuple[tuple[ActionCategory, re.Pattern[str], str], ...]] = (
    (
        ActionCategory.deploy,
        re.compile(r"\b(?:deploy|publish_site|release_prod)\b", re.IGNORECASE),
        "Public site deployment affects external infrastructure.",
    ),
    (
        ActionCategory.financial,
        re.compile(
            r"\b(?:payment|pay|charge|refund|transfer|billing|invoice|purchase)\b",
            re.IGNORECASE,
        ),
        "Financial transactions require explicit user approval.",
    ),
    (
        ActionCategory.external_message,
        re.compile(
            r"\b(?:send_email|send_sms|post_tweet|send_slack|send_webhook|broadcast)\b",
            re.IGNORECASE,
        ),
        "Sending external communications requires explicit approval.",
    ),
    (
        ActionCategory.user_account,
        re.compile(
            r"\b(?:delete_account|change_password|rotate_key|oauth_grant|"
            r"admin_role|billing_plan)\b",
            re.IGNORECASE,
        ),
        "Account or credential mutations require explicit approval.",
    ),
    (
        ActionCategory.bulk_delete,
        re.compile(r"\b(?:bulk_delete|purge_all|drop_table|truncate)\b", re.IGNORECASE),
        "Bulk destructive deletion is classified as high risk.",
    ),
)


def classify_action_risk(
    action_or_tool: str,
    args: Mapping[str, Any] | None = None,
    *,
    category: ActionCategory | str | None = None,
    declared_risk: RiskLevel | None = None,
) -> RiskAssessment:
    """Classify an action or tool invocation into a canonical RiskLevel."""
    if category is not None:
        cat = ActionCategory(str(category))
        if cat in _HIGH_RISK_CATEGORIES:
            return RiskAssessment(
                risk=RiskLevel.high,
                category=cat,
                reason=f"Category '{cat.value}' is unconditionally high risk.",
            )

    normalized = action_or_tool.strip().lower()
    if normalized in _TOOL_BASELINE_RISK:
        base_risk, base_cat = _TOOL_BASELINE_RISK[normalized]
        if args and normalized == "shell_exec":
            cmd = str(args.get("command", ""))
            if _BULK_DELETE_CMD_RE.search(cmd):
                return RiskAssessment(
                    risk=RiskLevel.high,
                    category=ActionCategory.bulk_delete,
                    reason="Recursive or bulk deletion shell command is high risk.",
                )
        if base_risk == RiskLevel.high:
            return RiskAssessment(
                risk=RiskLevel.high,
                category=base_cat,
                reason=f"Tool '{normalized}' performs high-risk '{base_cat.value}'.",
            )
        final_risk = (
            max(base_risk, declared_risk, key=_risk_rank)
            if declared_risk
            else base_risk
        )
        return RiskAssessment(
            risk=final_risk,
            category=base_cat,
            reason=f"Tool '{normalized}' baseline risk is '{final_risk.value}'.",
        )

    kw_target = normalized.replace("_", " ")
    for cat, pattern, reason in _CATEGORY_KEYWORDS:
        if pattern.search(normalized) or pattern.search(kw_target):
            return RiskAssessment(risk=RiskLevel.high, category=cat, reason=reason)

    fallback = declared_risk or RiskLevel.medium
    return RiskAssessment(
        risk=fallback,
        category=ActionCategory.sandbox_execution,
        reason=f"Unlisted action '{normalized}' assigned '{fallback.value}' risk.",
    )


def classify_risk(
    action_or_tool: str,
    args: Mapping[str, Any] | None = None,
    *,
    category: ActionCategory | str | None = None,
    declared_risk: RiskLevel | None = None,
) -> RiskLevel:
    """Return only the RiskLevel for a given action or tool call."""
    return classify_action_risk(
        action_or_tool,
        args,
        category=category,
        declared_risk=declared_risk,
    ).risk


def _risk_rank(level: RiskLevel) -> int:
    return {RiskLevel.low: 0, RiskLevel.medium: 1, RiskLevel.high: 2}[level]


__all__ = [
    "ActionCategory",
    "RiskAssessment",
    "classify_action_risk",
    "classify_risk",
]
