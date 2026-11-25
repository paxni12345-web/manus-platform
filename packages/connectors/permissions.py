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


_TP = ToolPermissionSpec
_L, _M, _H = RiskLevel.low, RiskLevel.medium, RiskLevel.high
_GD_RO = frozenset({"https://www.googleapis.com/auth/documents.readonly"})
_GD_RW = frozenset({"https://www.googleapis.com/auth/documents"})
_GS_RO = frozenset({"https://www.googleapis.com/auth/spreadsheets.readonly"})
_GS_RW = frozenset({"https://www.googleapis.com/auth/spreadsheets"})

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
    # Google Docs & Sheets
    "gdocs_read": _TP(_L, _GD_RO),
    "gdocs_create": _TP(_M, _GD_RW),
    "gdocs_append": _TP(_M, _GD_RW),
    "gdocs_replace_text": _TP(_M, _GD_RW),
    "gsheets_read_range": _TP(_L, _GS_RO),
    "gsheets_write_range": _TP(_M, _GS_RW),
    "gsheets_append_rows": _TP(_M, _GS_RW),
    "gsheets_create": _TP(_M, _GS_RW),
    # Discord
    "discord_list_guilds": _TP(_L, frozenset({"guilds"})),
    "discord_read_channel": _TP(_L, frozenset({"messages.read"})),
    "discord_create_thread": _TP(_M, frozenset({"bot"})),
    "discord_post_message": _TP(_H, frozenset({"bot"})),
    # Linear
    "linear_search_issues": _TP(_L, frozenset({"read"})),
    "linear_create_issue": _TP(_M, frozenset({"write"})),
    "linear_update_issue": _TP(_M, frozenset({"write"})),
    "linear_comment": _TP(_M, frozenset({"comments:create"})),
    # Jira
    "jira_search": _TP(_L, frozenset({"read:jira-work"})),
    "jira_get_issue": _TP(_L, frozenset({"read:jira-work"})),
    "jira_create_issue": _TP(_M, frozenset({"write:jira-work"})),
    "jira_transition": _TP(_M, frozenset({"write:jira-work"})),
    "jira_comment": _TP(_M, frozenset({"write:jira-work"})),
    # Outlook & OneDrive
    "outlook_search_mail": _TP(_L, frozenset({"Mail.Read"})),
    "outlook_list_events": _TP(_L, frozenset({"Calendars.Read"})),
    "outlook_create_event": _TP(_M, frozenset({"Calendars.ReadWrite"})),
    "outlook_send_mail": _TP(_H, frozenset({"Mail.Send"})),
    "onedrive_search": _TP(_L, frozenset({"Files.Read"})),
    "onedrive_read": _TP(_L, frozenset({"Files.Read"})),
    "onedrive_upload": _TP(_M, frozenset({"Files.ReadWrite"})),
    # Dropbox & Airtable
    "dropbox_search": _TP(_L, frozenset({"files.metadata.read"})),
    "dropbox_read": _TP(_L, frozenset({"files.content.read"})),
    "dropbox_upload": _TP(_M, frozenset({"files.content.write"})),
    "dropbox_share": _TP(_H, frozenset({"sharing.write"})),
    "airtable_list_bases": _TP(_L, frozenset({"schema.bases:read"})),
    "airtable_query": _TP(_L, frozenset({"data.records:read"})),
    "airtable_create_records": _TP(_M, frozenset({"data.records:write"})),
    "airtable_update_records": _TP(_M, frozenset({"data.records:write"})),
}


def get_tool_permission(tool_name: str) -> ToolPermissionSpec | None:
    """Return ToolPermissionSpec for a connector tool name, if registered."""
    return CONNECTOR_TOOL_PERMISSIONS.get(tool_name)


__all__ = [
    "CONNECTOR_TOOL_PERMISSIONS",
    "ToolPermissionSpec",
    "get_tool_permission",
]
