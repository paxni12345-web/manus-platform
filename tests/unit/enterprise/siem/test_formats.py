"""Unit tests for CEF, OCSF, and JSONL SIEM event formatting."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from packages.enterprise.siem import (
    SiemEvent,
    SiemFormat,
    format_batch,
    format_cef,
    format_ocsf,
)


def _sample_event() -> SiemEvent:
    return SiemEvent(
        event_id="evt-1",
        org_id="org-1",
        timestamp=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
        event_type="key.rotate",
        severity="high",
        actor_id="admin-1",
        resource="cmk-primary",
        outcome="success",
        attributes={"version": 2},
    )


def test_cef_format_matches_header_and_extensions() -> None:
    line = format_cef(_sample_event())
    assert line.startswith("CEF:0|Manus|Enterprise|1.0|key.rotate|key.rotate|8|")
    assert "externalId=evt-1" in line
    assert "suser=admin-1" in line
    assert "cs1=org-1" in line
    assert "version=2" in line


def test_ocsf_format_matches_schema_fields() -> None:
    doc = format_ocsf(_sample_event())
    assert doc["class_uid"] == 6003
    assert doc["severity_id"] == 4
    assert doc["activity_name"] == "key.rotate"
    assert doc["status"] == "success"
    assert isinstance(doc["metadata"], dict)
    assert doc["metadata"]["uid"] == "evt-1"


def test_jsonl_batch_serialization() -> None:
    raw = format_batch([_sample_event()], SiemFormat.jsonl)
    parsed = json.loads(raw)
    assert parsed["event_id"] == "evt-1"
    assert parsed["org_id"] == "org-1"
