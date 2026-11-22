"""Unit tests for packages/agent_core/safety/egress_audit.py."""

from __future__ import annotations

from packages.agent_core.safety.egress_audit import EgressAuditLog
from packages.contracts.common import new_task_id


def test_egress_audit_records_all_outbound_tools_per_task() -> None:
    log = EgressAuditLog()
    t1 = new_task_id()
    t2 = new_task_id()
    log.record(
        task_id=t1, tool_name="email_send", destination="a@b.com", bytes_sent=512
    )
    log.record(
        task_id=t1, tool_name="slack_post", destination="#general", bytes_sent=128
    )
    log.record(
        task_id=t2, tool_name="webhook", destination="https://x.io", bytes_sent=64
    )

    assert len(log.for_task(t1)) == 2
    assert log.total_bytes == 704
