"""Unit tests for ClaimReconciler and HandlerRegistry."""

from __future__ import annotations

import pytest

from packages.sandbox.operator.handlers import (
    ClaimReconciler,
    HandlerRegistry,
    InMemoryClusterClient,
)
from packages.sandbox.operator.metrics import OperatorMetrics


async def test_claim_reconciler_creates_and_deletes_pod_and_netpol() -> None:
    cluster = InMemoryClusterClient()
    metrics = OperatorMetrics()
    reconciler = ClaimReconciler(cluster=cluster, metrics=metrics)
    registry = HandlerRegistry()
    registry.register("claim.reconcile", reconciler.reconcile_claim)
    registry.register("claim.delete", reconciler.delete_claim)

    claim = {
        "metadata": {
            "name": "claim-abc",
            "namespace": "manus-sandboxes",
            "labels": {"manus.ai/sandbox-id": "sbx1234567890ab"},
        },
        "spec": {
            "taskId": "task-1",
            "image": "manus/sandbox:latest",
            "ttlSeconds": 600,
            "resources": {"cpuCores": 2.0, "memoryMb": 2048, "diskMb": 4096},
        },
    }

    status = await registry.dispatch("claim.reconcile", claim)
    assert status["phase"] == "Ready"
    assert status["podName"] == "sbx-sbx123456789"
    assert "expiresAt" in status
    assert len(await cluster.list_pods("manus-sandboxes")) == 1
    assert ("NetworkPolicy", "manus-sandboxes", "sbx-egress-sbx123456789") in (
        cluster.objects
    )

    del_status = await registry.dispatch("claim.delete", claim)
    assert del_status["phase"] == "Deleted"
    assert await cluster.list_pods("manus-sandboxes") == []

    with pytest.raises(KeyError):
        await registry.dispatch("claim.unknown", claim)
