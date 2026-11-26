"""Unit tests for DMCA takedown and counter-notice timeline & audit."""

from __future__ import annotations

from packages.marketplace.dmca import DmcaService, DmcaStatus


def test_dmca_case_maintains_complete_timeline_and_audit() -> None:
    svc = DmcaService()
    case = svc.file_takedown(
        listing_id="lst-9",
        claimant_id="rights-holder-1",
        reason="Unauthorized copy of proprietary template",
    )
    case = svc.execute_takedown(
        case.id, operator_id="legal-ops-1", note="Listing suspended"
    )
    case = svc.file_counter_notice(
        case.id, owner_id="creator-9", statement="Original MIT-licensed work"
    )
    case = svc.reinstate(
        case.id, operator_id="legal-ops-1", note="10-day window elapsed"
    )

    assert case.status == DmcaStatus.reinstated
    assert [e.action for e in case.timeline] == [
        "notice_received",
        "takedown_executed",
        "counter_notice_received",
        "reinstated",
    ]
    assert all(e.timestamp is not None and e.actor_id for e in case.timeline)
