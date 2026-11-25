"""Unit tests for cross-region backup, export, and log replication guard."""

from __future__ import annotations

import pytest

from packages.enterprise.residency import (
    CrossRegionGuard,
    CrossRegionTransferError,
    RegionMap,
    TransferKind,
    TransferRequest,
)


def _make_guard() -> CrossRegionGuard:
    rmap = RegionMap()
    rmap.register_org("org-eu", "eu-west-1")
    rmap.register_org(
        "org-strict-multi", "eu-west-1", {"us-east-1"}, strict_isolation=True
    )
    rmap.register_org("org-flex", "eu-west-1", {"us-east-1"}, strict_isolation=False)
    return CrossRegionGuard(rmap)


def test_intra_region_backup_and_logs_allowed() -> None:
    guard = _make_guard()
    for kind in (
        TransferKind.backup,
        TransferKind.log_replication,
        TransferKind.export,
    ):
        decision = guard.enforce_transfer(
            TransferRequest(
                org_id="org-eu",
                transfer_kind=kind,
                source_region="eu-west-1",
                destination_region="eu-west-1",
            )
        )
        assert decision.allowed is True


def test_cross_region_backup_and_logs_blocked() -> None:
    guard = _make_guard()
    for kind in (TransferKind.backup, TransferKind.log_replication):
        with pytest.raises(CrossRegionTransferError):
            guard.enforce_transfer(
                TransferRequest(
                    org_id="org-eu",
                    transfer_kind=kind,
                    source_region="eu-west-1",
                    destination_region="us-east-1",
                )
            )


def test_strict_isolation_blocks_even_between_allowed_regions_without_exception() -> (
    None
):
    guard = _make_guard()
    req = TransferRequest(
        org_id="org-strict-multi",
        transfer_kind=TransferKind.backup,
        source_region="eu-west-1",
        destination_region="us-east-1",
    )
    with pytest.raises(CrossRegionTransferError, match="strict_isolation"):
        guard.enforce_transfer(req)

    guard.register_exception("org-strict-multi", "exc-123")
    allowed = guard.enforce_transfer(
        req.model_copy(update={"approved_exception_id": "exc-123"})
    )
    assert allowed.allowed is True


def test_non_strict_allows_between_allowed_regions() -> None:
    guard = _make_guard()
    decision = guard.enforce_transfer(
        TransferRequest(
            org_id="org-flex",
            transfer_kind=TransferKind.log_replication,
            source_region="eu-west-1",
            destination_region="us-east-1",
        )
    )
    assert decision.allowed is True
