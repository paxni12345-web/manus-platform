"""Region mapping for enterprise data residency enforcement."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ResourceKind(StrEnum):
    """Resource categories subject to data residency controls."""

    llm = "llm"
    storage = "storage"
    db = "db"
    backup = "backup"
    log = "log"


class RegionEndpoints(BaseModel):
    """Allowed endpoints for a single residency region."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    region: str
    storage_endpoint: str
    db_endpoint: str
    llm_endpoints: tuple[str, ...] = ()
    backup_endpoint: str
    log_endpoint: str

    def endpoints_for(self, kind: ResourceKind) -> tuple[str, ...]:
        """Return configured endpoints for the requested resource kind."""
        mapping: dict[ResourceKind, tuple[str, ...]] = {
            ResourceKind.llm: self.llm_endpoints,
            ResourceKind.storage: (self.storage_endpoint,),
            ResourceKind.db: (self.db_endpoint,),
            ResourceKind.backup: (self.backup_endpoint,),
            ResourceKind.log: (self.log_endpoint,),
        }
        return mapping[kind]


class OrgResidencyConfig(BaseModel):
    """Organization residency policy binding primary and allowed regions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    primary_region: str
    allowed_regions: frozenset[str] = Field(default_factory=frozenset)
    strict_isolation: bool = True


DEFAULT_REGIONS: tuple[RegionEndpoints, ...] = (
    RegionEndpoints(
        region="us-east-1",
        storage_endpoint="s3.us-east-1.internal",
        db_endpoint="db.us-east-1.internal",
        llm_endpoints=("llm.us-east-1.internal",),
        backup_endpoint="backup.us-east-1.internal",
        log_endpoint="logs.us-east-1.internal",
    ),
    RegionEndpoints(
        region="eu-west-1",
        storage_endpoint="s3.eu-west-1.internal",
        db_endpoint="db.eu-west-1.internal",
        llm_endpoints=("llm.eu-west-1.internal",),
        backup_endpoint="backup.eu-west-1.internal",
        log_endpoint="logs.eu-west-1.internal",
    ),
    RegionEndpoints(
        region="ap-southeast-1",
        storage_endpoint="s3.ap-southeast-1.internal",
        db_endpoint="db.ap-southeast-1.internal",
        llm_endpoints=("llm.ap-southeast-1.internal",),
        backup_endpoint="backup.ap-southeast-1.internal",
        log_endpoint="logs.ap-southeast-1.internal",
    ),
)


class RegionMap:
    """Registry mapping organizations to regions and allowed regional endpoints."""

    def __init__(self, regions: tuple[RegionEndpoints, ...] = DEFAULT_REGIONS) -> None:
        self._regions: dict[str, RegionEndpoints] = {r.region: r for r in regions}
        self._orgs: dict[str, OrgResidencyConfig] = {}

    def register_region(self, endpoints: RegionEndpoints) -> None:
        """Register or update endpoint definitions for a region."""
        self._regions[endpoints.region] = endpoints

    def get_region(self, region: str) -> RegionEndpoints | None:
        """Return endpoint definitions for a region if registered."""
        return self._regions.get(region)

    def register_org(
        self,
        org_id: str,
        primary_region: str,
        allowed_regions: set[str] | frozenset[str] | None = None,
        *,
        strict_isolation: bool = True,
    ) -> OrgResidencyConfig:
        """Bind an organization to a primary region and optional secondary regions."""
        if primary_region not in self._regions:
            raise ValueError(f"Unknown primary region: {primary_region}")
        merged = frozenset(allowed_regions or set()) | {primary_region}
        unknown = merged - set(self._regions)
        if unknown:
            raise ValueError(f"Unknown regions in allowed_regions: {sorted(unknown)}")
        cfg = OrgResidencyConfig(
            org_id=org_id,
            primary_region=primary_region,
            allowed_regions=merged,
            strict_isolation=strict_isolation,
        )
        self._orgs[org_id] = cfg
        return cfg

    def get_org_config(self, org_id: str) -> OrgResidencyConfig | None:
        """Return the residency configuration for an organization."""
        return self._orgs.get(org_id)

    def allowed_endpoints(self, org_id: str, kind: ResourceKind) -> tuple[str, ...]:
        """Return all allowed endpoints of a given kind for an organization."""
        cfg = self._orgs.get(org_id)
        if cfg is None:
            return ()
        endpoints: list[str] = []
        for region in sorted(cfg.allowed_regions):
            reg = self._regions.get(region)
            if reg is not None:
                endpoints.extend(reg.endpoints_for(kind))
        return tuple(endpoints)

    def resolve_region_for_endpoint(
        self, endpoint: str, kind: ResourceKind
    ) -> str | None:
        """Resolve which registered region owns a given endpoint."""
        for region, reg in self._regions.items():
            if endpoint in reg.endpoints_for(kind):
                return region
        return None
