"""Unit tests for `packages.connectors.audit`."""

from __future__ import annotations

from packages.connectors.audit import ConnectorAuditLogger


def test_audit_logger_records_metadata_only() -> None:
    logger = ConnectorAuditLogger()
    rec = logger.record(
        actor_id="usr-1",
        account_id="acc-1",
        connector_id="gmail",
        tool_name="gmail_send",
        target="bob@example.com",
        payload_bytes=256,
    )
    assert rec.connector_id == "gmail"
    assert rec.payload_bytes == 256
    assert len(logger.list_records()) == 1
