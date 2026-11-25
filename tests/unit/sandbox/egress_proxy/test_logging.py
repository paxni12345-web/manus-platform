"""Unit tests for metadata-only EgressAuditLogger."""

from __future__ import annotations

from dataclasses import fields

from packages.sandbox.egress_proxy.logging import (
    EgressAuditEvent,
    EgressAuditLogger,
    InMemoryEgressAuditSink,
)


async def test_egress_audit_logger_records_metadata_only_no_payload() -> None:
    sink = InMemoryEgressAuditSink()
    logger = EgressAuditLogger(sink=sink)

    event = await logger.log_connection(
        sandbox_id="sbx-1",
        task_id="task-1",
        org_id="org-1",
        destination_host="  API.GitHub.COM ",
        destination_port=443,
        protocol="connect",
        allowed=True,
        bytes_sent=256,
        bytes_received=1024,
        reason="allowed",
    )

    assert len(sink.events) == 1
    assert event.destination_host == "api.github.com"
    assert event.protocol == "CONNECT"
    assert event.bytes_sent == 256
    assert event.bytes_received == 1024

    field_names = {f.name for f in fields(EgressAuditEvent)}
    assert "headers" not in field_names
    assert "body" not in field_names
    assert "payload" not in field_names
    assert "query" not in field_names
