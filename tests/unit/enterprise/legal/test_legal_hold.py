"""Unit tests for LegalHoldRegistry."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.enterprise.legal.legal_hold import LegalHoldRegistry


def test_legal_hold_applies_immediately_to_new_data() -> None:
    registry = LegalHoldRegistry()
    now = datetime(2026, 11, 26, 10, 0, tzinfo=UTC)
    registry.create_hold(
        hold_id="hold_1",
        org_id="org_1",
        reason="Litigation preservation",
        created_by="legal_1",
        user_ids=["user_42"],
        keywords=["Project Phoenix"],
    )

    # New data arriving right after hold creation is immediately matched.
    matched_by_user = registry.matching_holds(
        org_id="org_1",
        user_id="user_42",
        content="routine message",
        created_at=now + timedelta(seconds=1),
    )
    assert [h.hold_id for h in matched_by_user] == ["hold_1"]

    matched_by_kw = registry.matching_holds(
        org_id="org_1",
        user_id="user_99",
        content="Notes on Project Phoenix deal",
        created_at=now + timedelta(seconds=2),
    )
    assert [h.hold_id for h in matched_by_kw] == ["hold_1"]

    registry.release_hold("hold_1")
    assert (
        registry.matching_holds(org_id="org_1", user_id="user_42", content="anything")
        == []
    )
