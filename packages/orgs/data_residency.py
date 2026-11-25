"""Per-organization data residency policy and cross-region write isolation.

Callers: Storage/DB routers, file upload services, org settings.
Constraints: An org pinned to a region cannot write metadata or files to another region.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Permission
from packages.orgs.rbac import require_permission


class DataRegion(StrEnum):
    """Supported data residency regions for metadata and object storage."""

    us_east = "us-east-1"
    eu_west = "eu-west-1"
    ap_southeast = "ap-southeast-1"


@dataclass(frozen=True, slots=True)
class RegionStorageTargets:
    """Resolved regional endpoints/buckets for metadata and file storage."""

    region: DataRegion
    db_shard: str
    s3_bucket: str


REGION_DEFAULTS: Final[dict[DataRegion, RegionStorageTargets]] = {
    DataRegion.us_east: RegionStorageTargets(
        region=DataRegion.us_east,
        db_shard="pg-us-east-1",
        s3_bucket="manus-files-us-east-1",
    ),
    DataRegion.eu_west: RegionStorageTargets(
        region=DataRegion.eu_west,
        db_shard="pg-eu-west-1",
        s3_bucket="manus-files-eu-west-1",
    ),
    DataRegion.ap_southeast: RegionStorageTargets(
        region=DataRegion.ap_southeast,
        db_shard="pg-ap-southeast-1",
        s3_bucket="manus-files-ap-southeast-1",
    ),
}


@dataclass(frozen=True, slots=True)
class OrgResidencyPolicy:
    """Pinned data residency configuration for a single organization."""

    org_id: str
    region: DataRegion
    db_shard: str
    s3_bucket: str
    locked: bool = True


class DataResidencyService:
    """Manages per-org data residency and enforces regional write isolation."""

    def __init__(self, default_region: DataRegion = DataRegion.us_east) -> None:
        self._default_region = default_region
        self._policies: dict[str, OrgResidencyPolicy] = {}

    def set_org_region(
        self,
        org_id: str,
        actor: Member,
        region: DataRegion | str,
        *,
        locked: bool = True,
    ) -> OrgResidencyPolicy:
        """Pin an organization to a data residency region."""
        require_permission(actor, Permission.org_manage)
        target_region = DataRegion(region)
        existing = self._policies.get(org_id)
        if (
            existing is not None
            and existing.locked
            and existing.region != target_region
        ):
            raise AppError(
                ErrorCode.ORG_POLICY_CONFLICT,
                f"Organization {org_id} residency is locked to "
                f"{existing.region.value}.",
            )
        targets = REGION_DEFAULTS[target_region]
        policy = OrgResidencyPolicy(
            org_id=org_id,
            region=target_region,
            db_shard=targets.db_shard,
            s3_bucket=targets.s3_bucket,
            locked=locked,
        )
        self._policies[org_id] = policy
        return policy

    def get_org_policy(self, org_id: str) -> OrgResidencyPolicy:
        """Return the organization's residency policy, falling back to default."""
        if org_id in self._policies:
            return self._policies[org_id]
        targets = REGION_DEFAULTS[self._default_region]
        return OrgResidencyPolicy(
            org_id=org_id,
            region=self._default_region,
            db_shard=targets.db_shard,
            s3_bucket=targets.s3_bucket,
            locked=False,
        )

    def resolve_targets(self, org_id: str) -> RegionStorageTargets:
        """Resolve metadata shard and file bucket for an organization."""
        policy = self.get_org_policy(org_id)
        return RegionStorageTargets(
            region=policy.region,
            db_shard=policy.db_shard,
            s3_bucket=policy.s3_bucket,
        )

    def assert_write_allowed(
        self,
        org_id: str,
        *,
        target_region: DataRegion | str | None = None,
        db_shard: str | None = None,
        s3_bucket: str | None = None,
    ) -> RegionStorageTargets:
        """Verify metadata/file write targets match the org's pinned region."""
        policy = self.get_org_policy(org_id)
        if target_region is not None:
            resolved = DataRegion(target_region)
            if resolved != policy.region:
                raise AppError(
                    ErrorCode.ORG_POLICY_CONFLICT,
                    f"Cross-region write denied: org {org_id} is pinned to "
                    f"{policy.region.value}, got {resolved.value}.",
                )
        if db_shard is not None and db_shard != policy.db_shard:
            raise AppError(
                ErrorCode.ORG_POLICY_CONFLICT,
                f"Cross-region metadata write denied: expected {policy.db_shard}, "
                f"got {db_shard}.",
            )
        if s3_bucket is not None and s3_bucket != policy.s3_bucket:
            raise AppError(
                ErrorCode.ORG_POLICY_CONFLICT,
                f"Cross-region file write denied: expected bucket {policy.s3_bucket}, "
                f"got {s3_bucket}.",
            )
        return RegionStorageTargets(
            region=policy.region,
            db_shard=policy.db_shard,
            s3_bucket=policy.s3_bucket,
        )


__all__ = [
    "REGION_DEFAULTS",
    "DataRegion",
    "DataResidencyService",
    "OrgResidencyPolicy",
    "RegionStorageTargets",
]
