"""Unit tests for packages/orgs/data_residency.py."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.data_residency import DataRegion, DataResidencyService


def test_org_pinned_to_region_blocks_cross_region_metadata_and_file_writes() -> None:
    svc = DataResidencyService()
    owner = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-owner"),
        role=Role.owner,
        status="active",
    )
    policy = svc.set_org_region("org-eu", owner, DataRegion.eu_west)
    assert policy.region == DataRegion.eu_west

    targets = svc.assert_write_allowed(
        "org-eu",
        target_region=DataRegion.eu_west,
        db_shard="pg-eu-west-1",
        s3_bucket="manus-files-eu-west-1",
    )
    assert targets.region == DataRegion.eu_west

    with pytest.raises(AppError) as exc_region:
        svc.assert_write_allowed("org-eu", target_region=DataRegion.us_east)
    assert exc_region.value.code == ErrorCode.ORG_POLICY_CONFLICT

    with pytest.raises(AppError) as exc_shard:
        svc.assert_write_allowed("org-eu", db_shard="pg-us-east-1")
    assert exc_shard.value.code == ErrorCode.ORG_POLICY_CONFLICT

    with pytest.raises(AppError) as exc_bucket:
        svc.assert_write_allowed("org-eu", s3_bucket="manus-files-ap-southeast-1")
    assert exc_bucket.value.code == ErrorCode.ORG_POLICY_CONFLICT


def test_locked_residency_cannot_be_changed_and_requires_org_manage() -> None:
    svc = DataResidencyService()
    owner = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-owner"),
        role=Role.owner,
        status="active",
    )
    member = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-member"),
        role=Role.member,
        status="active",
    )

    with pytest.raises(AppError) as exc_perm:
        svc.set_org_region("org-ap", member, DataRegion.ap_southeast)
    assert exc_perm.value.code == ErrorCode.ORG_PERMISSION_DENIED

    svc.set_org_region("org-ap", owner, DataRegion.ap_southeast, locked=True)
    with pytest.raises(AppError) as exc_lock:
        svc.set_org_region("org-ap", owner, DataRegion.us_east)
    assert exc_lock.value.code == ErrorCode.ORG_POLICY_CONFLICT
