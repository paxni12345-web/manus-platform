"""Unit tests for `packages.connectors.permissions`."""

from __future__ import annotations

from packages.connectors.permissions import (
    CONNECTOR_TOOL_PERMISSIONS,
    get_tool_permission,
)
from packages.contracts.tool import RiskLevel


def test_permissions_table_covers_all_7_selected_connectors() -> None:
    expected_prefixes = (
        "gmail_",
        "gcal_",
        "gdrive_",
        "slack_",
        "gh_",
        "notion_",
        "line_",
    )
    for prefix in expected_prefixes:
        assert any(name.startswith(prefix) for name in CONNECTOR_TOOL_PERMISSIONS)

    send = get_tool_permission("gmail_send")
    assert send is not None and send.risk == RiskLevel.high
    search = get_tool_permission("gmail_search")
    assert search is not None and search.risk == RiskLevel.low
    draft = get_tool_permission("gmail_draft")
    assert draft is not None and draft.risk == RiskLevel.medium
