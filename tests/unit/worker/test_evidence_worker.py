"""Unit tests for EvidenceWorker: single collector failure does not halt others."""

from __future__ import annotations

import pytest

from apps.worker.evidence_worker import CollectorSpec, EvidenceWorker


@pytest.mark.asyncio
async def test_evidence_worker_isolates_collector_failures() -> None:
    """A raising collector records an error while remaining collectors still succeed."""

    def broken(_org_id: str) -> dict[str, object]:
        raise RuntimeError("collector timeout")

    async def healthy_async(_org_id: str) -> dict[str, object]:
        return {"ok": True, "summary": "MFA enforced"}

    def healthy_sync(_org_id: str) -> dict[str, object]:
        return {"ok": False, "summary": "Missing backup drill"}

    worker = EvidenceWorker(
        [
            CollectorSpec("broken_ctrl", broken),
            CollectorSpec("mfa_enforced", healthy_async),
            CollectorSpec("backup_restore_tested", healthy_sync),
        ]
    )
    res = await worker.run_for_org("org-1")
    assert "broken_ctrl" in res.errors
    assert [r.control_id for r in res.records] == [
        "mfa_enforced",
        "backup_restore_tested",
    ]
    assert [r.result for r in res.records] == ["pass", "fail"]
    assert all(len(r.sha256_hash) == 64 for r in res.records)
