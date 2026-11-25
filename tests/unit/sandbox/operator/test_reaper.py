"""Unit tests for OperatorReaper orphan, expired, and stuck pod cleanup."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.sandbox.operator.handlers import InMemoryClusterClient
from packages.sandbox.operator.reaper import OperatorReaper


async def test_operator_reaper_deletes_expired_orphaned_and_stuck_pods() -> None:
    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    cluster = InMemoryClusterClient()
    ns = "manus-sandboxes"

    pods = [
        {
            "kind": "Pod",
            "metadata": {
                "name": "pod-expired",
                "namespace": ns,
                "labels": {"manus.ai/sandbox-id": "sbx-active"},
                "annotations": {
                    "manus.ai/expires-at": (now - timedelta(seconds=10)).isoformat()
                },
            },
            "status": {"phase": "Running"},
        },
        {
            "kind": "Pod",
            "metadata": {
                "name": "pod-orphan",
                "namespace": ns,
                "labels": {"manus.ai/sandbox-id": "sbx-gone"},
            },
            "status": {"phase": "Running"},
        },
        {
            "kind": "Pod",
            "metadata": {
                "name": "pod-stuck",
                "namespace": ns,
                "labels": {"manus.ai/sandbox-id": "sbx-active"},
                "creationTimestamp": (now - timedelta(seconds=600)).isoformat(),
            },
            "status": {"phase": "Pending"},
        },
        {
            "kind": "Pod",
            "metadata": {
                "name": "pod-healthy",
                "namespace": ns,
                "labels": {"manus.ai/sandbox-id": "sbx-active"},
            },
            "status": {"phase": "Running"},
        },
    ]
    for p in pods:
        await cluster.apply(p)

    reaper = OperatorReaper(cluster=cluster, pending_grace_seconds=300)
    report = await reaper.reap_namespace(
        ns, active_claim_sandbox_ids={"sbx-active"}, now=now
    )

    assert report.inspected == 4
    assert set(report.reaped_pods) == {"pod-expired", "pod-orphan", "pod-stuck"}
    assert report.reasons["pod-expired"] == "ttl_expired"
    assert report.reasons["pod-orphan"] == "orphaned_pod"
    assert report.reasons["pod-stuck"] == "stuck_pending"
    remaining = await cluster.list_pods(ns)
    assert [p["metadata"]["name"] for p in remaining] == ["pod-healthy"]
