"""Scoped partner API key authentication and sub-org/quota operations."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field

from packages.partners.sub_orgs import SubOrg, SubOrgService


class PartnerApiAuthError(PermissionError):
    """Raised when a partner API key is invalid, revoked, or lacks scope."""


@dataclass(frozen=True)
class PartnerApiKey:
    """Hashed API key bound to a single partner and explicit permission scopes."""

    key_id: str
    partner_id: str
    key_hash: str
    scopes: frozenset[str]
    revoked: bool = False


def _hash_secret(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


@dataclass
class PartnerApiGateway:
    """Scoped partner API for managing sub-orgs and quotas without cross-org access."""

    sub_orgs: SubOrgService
    _keys_by_hash: dict[str, PartnerApiKey] = field(default_factory=dict)

    def issue_key(
        self, *, partner_id: str, scopes: frozenset[str]
    ) -> tuple[str, PartnerApiKey]:
        """Issue a new partner API key and store only its SHA-256 hash."""
        raw_key = f"pk_partner_{secrets.token_urlsafe(24)}"
        record = PartnerApiKey(
            key_id=f"key_{secrets.token_hex(6)}",
            partner_id=partner_id,
            key_hash=_hash_secret(raw_key),
            scopes=scopes,
        )
        self._keys_by_hash[record.key_hash] = record
        return raw_key, record

    def authenticate(self, raw_key: str, *, required_scope: str) -> PartnerApiKey:
        """Authenticate a raw API key and verify required scope."""
        rec = self._keys_by_hash.get(_hash_secret(raw_key))
        if rec is None or rec.revoked:
            raise PartnerApiAuthError("Invalid or revoked partner API key")
        if required_scope not in rec.scopes:
            raise PartnerApiAuthError(f"Missing required scope: {required_scope}")
        return rec

    def list_orgs(self, raw_key: str) -> list[SubOrg]:
        """List sub-orgs belonging strictly to the authenticated partner."""
        key = self.authenticate(raw_key, required_scope="orgs:read")
        return self.sub_orgs.list_for_partner(key.partner_id)

    def set_org_quota(
        self, raw_key: str, *, sub_org_id: str, seat_quota: int
    ) -> SubOrg:
        """Update a sub-org's seat quota if owned by the key's partner."""
        key = self.authenticate(raw_key, required_scope="quotas:write")
        return self.sub_orgs.update_quota(
            partner_id=key.partner_id,
            sub_org_id=sub_org_id,
            seat_quota=seat_quota,
        )
