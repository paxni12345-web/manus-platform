"""Data residency enforcement for LLM, storage, DB, backup, and log calls."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from packages.enterprise.residency.region_map import RegionMap, ResourceKind


class ResidencyViolationError(PermissionError):
    """Raised when an operation attempts to leave an organization's allowed region."""

    def __init__(
        self,
        org_id: str,
        resource_kind: ResourceKind,
        target_region: str,
        reason: str,
    ) -> None:
        self.org_id = org_id
        self.resource_kind = resource_kind
        self.target_region = target_region
        self.reason = reason
        super().__init__(
            f"Residency violation for org={org_id} kind={resource_kind} "
            f"region={target_region}: {reason}"
        )


class ResidencyDecision(BaseModel):
    """Outcome of evaluating a regional resource access request."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    org_id: str
    resource_kind: ResourceKind
    target_region: str
    reason: str


class ResidencyEnforcer:
    """Enforces that org data and model calls stay within allowed regions."""

    def __init__(self, region_map: RegionMap) -> None:
        self._region_map = region_map

    def check_call(
        self,
        org_id: str,
        resource_kind: ResourceKind,
        target_region: str,
        endpoint: str | None = None,
    ) -> ResidencyDecision:
        """Evaluate whether a resource call is permitted under org residency."""
        cfg = self._region_map.get_org_config(org_id)
        if cfg is None:
            return ResidencyDecision(
                allowed=False,
                org_id=org_id,
                resource_kind=resource_kind,
                target_region=target_region,
                reason="organization has no registered residency configuration",
            )
        if target_region not in cfg.allowed_regions:
            return ResidencyDecision(
                allowed=False,
                org_id=org_id,
                resource_kind=resource_kind,
                target_region=target_region,
                reason=(
                    f"target region {target_region!r} not in allowed regions "
                    f"{sorted(cfg.allowed_regions)}"
                ),
            )
        if endpoint is not None:
            resolved = self._region_map.resolve_region_for_endpoint(
                endpoint, resource_kind
            )
            if resolved is None or resolved != target_region:
                return ResidencyDecision(
                    allowed=False,
                    org_id=org_id,
                    resource_kind=resource_kind,
                    target_region=target_region,
                    reason=(
                        f"endpoint {endpoint!r} does not belong to "
                        f"region {target_region!r}"
                    ),
                )
        return ResidencyDecision(
            allowed=True,
            org_id=org_id,
            resource_kind=resource_kind,
            target_region=target_region,
            reason="within allowed residency region",
        )

    def enforce_call(
        self,
        org_id: str,
        resource_kind: ResourceKind,
        target_region: str,
        endpoint: str | None = None,
    ) -> ResidencyDecision:
        """Enforce residency policy, raising ResidencyViolationError on denial."""
        decision = self.check_call(
            org_id=org_id,
            resource_kind=resource_kind,
            target_region=target_region,
            endpoint=endpoint,
        )
        if not decision.allowed:
            raise ResidencyViolationError(
                org_id=org_id,
                resource_kind=resource_kind,
                target_region=target_region,
                reason=decision.reason,
            )
        return decision

    def enforce_llm_call(
        self, org_id: str, target_region: str, endpoint: str | None = None
    ) -> ResidencyDecision:
        """Enforce residency for an LLM inference call."""
        return self.enforce_call(org_id, ResourceKind.llm, target_region, endpoint)

    def enforce_storage_call(
        self, org_id: str, target_region: str, endpoint: str | None = None
    ) -> ResidencyDecision:
        """Enforce residency for an object storage call."""
        return self.enforce_call(org_id, ResourceKind.storage, target_region, endpoint)

    def enforce_db_call(
        self, org_id: str, target_region: str, endpoint: str | None = None
    ) -> ResidencyDecision:
        """Enforce residency for a database call."""
        return self.enforce_call(org_id, ResourceKind.db, target_region, endpoint)
