"""Policy versioning, immediate rollback, and audit trail."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import UtcDateTime, utc_now
from packages.contracts.security_ext2 import PolicyDoc
from packages.security.ext2.policy_lang.parser import parse_policy


class PolicyAuditEntry(BaseModel):
    """Audit record for policy publish or rollback operations."""

    model_config = ConfigDict(frozen=True)

    org_id: str
    version: int
    action: str
    actor: str
    reason: str
    recorded_at: UtcDateTime = Field(default_factory=utc_now)


class PolicyVersionStore:
    """In-memory versioned PolicyDoc store with immediate rollback and audit log."""

    def __init__(self) -> None:
        self._versions: dict[str, list[PolicyDoc]] = {}
        self._active_version: dict[str, int] = {}
        self.audit_log: list[PolicyAuditEntry] = []

    def publish(
        self,
        org_id: str,
        source: str,
        *,
        actor: str,
        reason: str = "publish",
    ) -> PolicyDoc:
        """Validate, version, and activate a new PolicyDoc for org_id."""
        parse_policy(source)
        docs = self._versions.setdefault(org_id, [])
        next_ver = len(docs) + 1
        doc = PolicyDoc(
            org_id=org_id,
            version=next_ver,
            source=source,
            status="active",
            created_by=actor,
        )
        docs.append(doc)
        self._active_version[org_id] = next_ver
        self.audit_log.append(
            PolicyAuditEntry(
                org_id=org_id,
                version=next_ver,
                action="publish",
                actor=actor,
                reason=reason,
            )
        )
        return doc

    def get_active(self, org_id: str) -> PolicyDoc | None:
        """Return the currently active PolicyDoc for org_id."""
        ver = self._active_version.get(org_id)
        if ver is None:
            return None
        return self._versions[org_id][ver - 1]

    def rollback(
        self,
        org_id: str,
        target_version: int,
        *,
        actor: str,
        reason: str,
    ) -> PolicyDoc:
        """Immediately roll back the active policy for org_id to target_version."""
        docs = self._versions.get(org_id, [])
        if target_version < 1 or target_version > len(docs):
            raise ValueError(f"Unknown version {target_version} for org '{org_id}'.")
        self._active_version[org_id] = target_version
        self.audit_log.append(
            PolicyAuditEntry(
                org_id=org_id,
                version=target_version,
                action="rollback",
                actor=actor,
                reason=reason,
            )
        )
        return docs[target_version - 1]

    def history(self, org_id: str) -> list[PolicyDoc]:
        """Return all PolicyDoc versions for org_id in chronological order."""
        return list(self._versions.get(org_id, []))
