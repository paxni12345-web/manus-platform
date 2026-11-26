"""Unit tests for content-free partner usage rollup."""

from __future__ import annotations

from dataclasses import fields
from decimal import Decimal

from packages.partners.usage_rollup import (
    OrgUsageRecord,
    PartnerUsageRollup,
    UsageRollupService,
)


def test_usage_rollup_aggregates_without_exposing_content() -> None:
    svc = UsageRollupService()
    svc.record_usage(
        OrgUsageRecord(
            partner_id="p-1",
            sub_org_id="org-1",
            period="2026-11",
            tasks_run=12,
            tokens_used=5000,
            compute_credits=Decimal("12.50"),
        )
    )
    svc.record_usage(
        OrgUsageRecord(
            partner_id="p-1",
            sub_org_id="org-2",
            period="2026-11",
            tasks_run=8,
            tokens_used=3000,
            compute_credits=Decimal("7.50"),
        )
    )
    svc.record_usage(
        OrgUsageRecord(
            partner_id="p-other",
            sub_org_id="org-9",
            period="2026-11",
            tasks_run=99,
            tokens_used=99999,
            compute_credits=Decimal("100.00"),
        )
    )

    rollup = svc.rollup_for_partner(partner_id="p-1", period="2026-11")
    assert rollup.active_sub_orgs == 2
    assert rollup.total_tasks_run == 20
    assert rollup.total_tokens_used == 8000
    assert rollup.total_compute_credits == Decimal("20.00")

    rollup_fields = {f.name for f in fields(PartnerUsageRollup)}
    assert rollup_fields == {
        "partner_id",
        "period",
        "active_sub_orgs",
        "total_tasks_run",
        "total_tokens_used",
        "total_compute_credits",
    }
