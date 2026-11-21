"""Connector tool risk and required-scope lookup table.

Callers: Connector tool definitions, ToolFactory, and security risk_classifier.
Constraints: Read=low, write/create/draft=medium, send/delete/share=high.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from packages.contracts.tool import RiskLevel


@dataclass(frozen=True, slots=True)
class ToolPermissionSpec:
    """Risk classification and required OAuth scopes for a connector tool."""

    risk: RiskLevel
    required_scopes: frozenset[str]


CONNECTOR_TOOL_PERMISSIONS: Final[dict[str, ToolPermissionSpec]] = {
    # Gmail
    "gmail_search": ToolPermissionSpec(
        RiskLevel.low, frozenset({"https://www.googleapis.com/auth/gmail.readonly"})
    ),
    "gmail_read": ToolPermissionSpec(
        RiskLevel.low, frozenset({"https://www.googleapis.com/auth/gmail.readonly"})
    ),
    "gmail_attachment_download": ToolPermissionSpec(
        RiskLevel.low, frozenset({"https://www.googleapis.com/auth/gmail.readonly"})
    ),
    "gmail_draft": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"https://www.googleapis.com/auth/gmail.compose"})
    ),
    "gmail_label": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"https://www.googleapis.com/auth/gmail.modify"})
    ),
    "gmail_send": ToolPermissionSpec(
        RiskLevel.high, frozenset({"https://www.googleapis.com/auth/gmail.send"})
    ),
    # Google Calendar
    "gcal_list_events": ToolPermissionSpec(
        RiskLevel.low, frozenset({"https://www.googleapis.com/auth/calendar.readonly"})
    ),
    "gcal_find_free_time": ToolPermissionSpec(
        RiskLevel.low, frozenset({"https://www.googleapis.com/auth/calendar.readonly"})
    ),
    "gcal_create_event": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"https://www.googleapis.com/auth/calendar.events"})
    ),
    "gcal_update_event": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"https://www.googleapis.com/auth/calendar.events"})
    ),
    "gcal_delete_event": ToolPermissionSpec(
        RiskLevel.high, frozenset({"https://www.googleapis.com/auth/calendar.events"})
    ),
    # Google Drive
    "gdrive_search": ToolPermissionSpec(
        RiskLevel.low, frozenset({"https://www.googleapis.com/auth/drive.readonly"})
    ),
    "gdrive_read": ToolPermissionSpec(
        RiskLevel.low, frozenset({"https://www.googleapis.com/auth/drive.readonly"})
    ),
    "gdrive_upload": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"https://www.googleapis.com/auth/drive.file"})
    ),
    "gdrive_move": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"https://www.googleapis.com/auth/drive.file"})
    ),
    "gdrive_share": ToolPermissionSpec(
        RiskLevel.high, frozenset({"https://www.googleapis.com/auth/drive.file"})
    ),
    # Slack
    "slack_search": ToolPermissionSpec(RiskLevel.low, frozenset({"search:read"})),
    "slack_read_channel": ToolPermissionSpec(
        RiskLevel.low, frozenset({"channels:history"})
    ),
    "slack_list_channels": ToolPermissionSpec(
        RiskLevel.low, frozenset({"channels:read"})
    ),
    "slack_post_message": ToolPermissionSpec(RiskLevel.high, frozenset({"chat:write"})),
    "slack_reply_thread": ToolPermissionSpec(RiskLevel.high, frozenset({"chat:write"})),
    # GitHub
    "gh_search_code": ToolPermissionSpec(RiskLevel.low, frozenset({"repo"})),
    "gh_read_file": ToolPermissionSpec(RiskLevel.low, frozenset({"repo"})),
    "gh_list_issues": ToolPermissionSpec(RiskLevel.low, frozenset({"repo"})),
    "gh_list_prs": ToolPermissionSpec(RiskLevel.low, frozenset({"repo"})),
    "gh_create_issue": ToolPermissionSpec(RiskLevel.medium, frozenset({"repo"})),
    "gh_comment": ToolPermissionSpec(RiskLevel.medium, frozenset({"repo"})),
    "gh_create_pr": ToolPermissionSpec(RiskLevel.high, frozenset({"repo"})),
    # Notion
    "notion_search": ToolPermissionSpec(RiskLevel.low, frozenset({"read_content"})),
    "notion_read_page": ToolPermissionSpec(RiskLevel.low, frozenset({"read_content"})),
    "notion_query_database": ToolPermissionSpec(
        RiskLevel.low, frozenset({"read_content"})
    ),
    "notion_create_page": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"insert_content"})
    ),
    "notion_update_page": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"update_content"})
    ),
    # LINE
    "line_get_profile": ToolPermissionSpec(RiskLevel.low, frozenset({"profile"})),
    "line_rich_menu_set": ToolPermissionSpec(
        RiskLevel.medium, frozenset({"messaging"})
    ),
    "line_push_message": ToolPermissionSpec(RiskLevel.high, frozenset({"messaging"})),
    "line_reply_message": ToolPermissionSpec(RiskLevel.high, frozenset({"messaging"})),
}


def get_tool_permission(tool_name: str) -> ToolPermissionSpec | None:
    """Return ToolPermissionSpec for a connector tool name, if registered."""
    return CONNECTOR_TOOL_PERMISSIONS.get(tool_name)


__all__ = [
    "CONNECTOR_TOOL_PERMISSIONS",
    "ToolPermissionSpec",
    "get_tool_permission",
]
