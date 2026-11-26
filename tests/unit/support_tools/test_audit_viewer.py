"""Unit tests for support audit viewer with self-auditing searches and exports."""

from __future__ import annotations

import json

from packages.support_tools.audit_viewer import SupportAuditViewer


def test_every_search_and_export_is_recorded_in_audit_log() -> None:
    viewer = SupportAuditViewer()
    viewer.record(
        actor_id="agent-1",
        action="impersonation_started",
        target_account="user-9",
        ticket_id="SUP-9",
    )
    hits = viewer.search(viewer_id="lead-1", target_account="user-9")
    assert len(hits) == 1

    exported = viewer.export_json(viewer_id="sec-1", target_account="user-9")
    parsed = json.loads(exported)
    assert [item["action"] for item in parsed] == [
        "impersonation_started",
        "audit_search",
    ]

    all_events = viewer.search(viewer_id="auditor-1")
    actions = [ev.action for ev in all_events]
    assert "impersonation_started" in actions
    assert "audit_search" in actions
    assert "audit_export" in actions
