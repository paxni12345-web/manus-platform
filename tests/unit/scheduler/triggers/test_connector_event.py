"""Unit tests for connector event adapter."""

from __future__ import annotations

from packages.scheduler.triggers.connector_event import normalize_connector_event


def test_normalize_connector_event_extracts_canonical_fields() -> None:
    ev = normalize_connector_event(
        connector_id="github",
        raw_event={"id": "evt-1", "type": "issues.opened", "title": "Bug"},
    )
    assert ev.connector_id == "github"
    assert ev.event_type == "issues.opened"
    payload = ev.to_payload()
    assert payload["title"] == "Bug"
