"""Unit tests for `packages.notifications.digest`."""

from __future__ import annotations

from decimal import Decimal

from packages.notifications.digest import build_digest


def test_build_digest_skips_empty_and_aggregates_tasks() -> None:
    assert build_digest(user_id="u1", task_records=[]) is None

    summary = build_digest(
        user_id="u1",
        task_records=[
            {"title": "Report A", "status": "completed", "spent_usd": "0.25"},
            {"title": "Report B", "status": "failed", "spent_usd": "0.10"},
        ],
    )
    assert summary is not None
    assert summary.completed_tasks == 1
    assert summary.failed_tasks == 1
    assert summary.total_spent_usd == Decimal("0.35")
