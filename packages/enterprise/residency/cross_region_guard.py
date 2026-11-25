"""Cross-region transfer guard for backups, exports, and log replication."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from packages.enterprise.residency.region_map import RegionMap


class TransferKind(StrEnum):
    """Types of data movement evaluated by the cross-region guard."""

    backup = "backup"
    export = "export"
    log_replication = "log_replication"
    snapshot = "snapshot"
    archive = "archive"


class CrossRegionTransferError(PermissionError):
    """Raised when a backup, export, or log transfer violates residency boundaries."""

    def __init__(self, org_id: str, kind: TransferKind, reason: str) -> None:
        self.org_id = org_id
        self.kind = kind
        self.reason = reason
        super().__init__(f"Cross-region {kind} blocked for org={org_id}: {reason}")


class TransferRequest(BaseModel):
    """Request to move or replicate data between regions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    transfer_kind: TransferKind
    source_region: str
    destination_region: str
    contains_customer_data: bool = True
    approved_exception_id: str | None = None


class TransferDecision(BaseModel):
    """Decision returned by CrossRegionGuard."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    reason: str
    requires_encryption: bool = True


class CrossRegionGuard:
    """Prevents unauthorized cross-region backups, exports, and log replication."""

    def __init__(self, region_map: RegionMap) -> None:
        self._region_map = region_map
        self._approved_exceptions: dict[str, set[str]] = {}

    def register_exception(self, org_id: str, exception_id: str) -> None:
        """Register an approved cross-region transfer exception for an org."""
        self._approved_exceptions.setdefault(org_id, set()).add(exception_id)

    def check_transfer(self, request: TransferRequest) -> TransferDecision:
        """Evaluate whether a data transfer request is permitted."""
        cfg = self._region_map.get_org_config(request.org_id)
        if cfg is None:
            return TransferDecision(
                allowed=False,
                reason="organization has no registered residency configuration",
            )
        if request.source_region not in cfg.allowed_regions:
            return TransferDecision(
                allowed=False,
                reason=f"source region {request.source_region!r} is not allowed",
            )
        if request.destination_region not in cfg.allowed_regions:
            return TransferDecision(
                allowed=False,
                reason=(
                    f"destination region {request.destination_region!r} is outside "
                    f"allowed regions {sorted(cfg.allowed_regions)}"
                ),
            )
        if request.source_region == request.destination_region:
            return TransferDecision(
                allowed=True,
                reason="intra-region transfer permitted",
            )
        if cfg.strict_isolation:
            exc_id = request.approved_exception_id
            valid_exc = exc_id is not None and exc_id in self._approved_exceptions.get(
                request.org_id, set()
            )
            if not valid_exc:
                return TransferDecision(
                    allowed=False,
                    reason=(
                        f"cross-region {request.transfer_kind} from "
                        f"{request.source_region!r} to {request.destination_region!r} "
                        "blocked under strict_isolation"
                    ),
                )
        return TransferDecision(
            allowed=True,
            reason="cross-region transfer permitted",
        )

    def enforce_transfer(self, request: TransferRequest) -> TransferDecision:
        """Enforce cross-region transfer rules, raising on violation."""
        decision = self.check_transfer(request)
        if not decision.allowed:
            raise CrossRegionTransferError(
                org_id=request.org_id,
                kind=request.transfer_kind,
                reason=decision.reason,
            )
        return decision
