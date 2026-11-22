"""BYOK (Bring Your Own Key) resolver with strict per-org and per-user isolation.

Callers: LLM client, provider factory, and unit tests.
Constraints: Never falls back to another org's key; never logs API keys.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import SecretStr

from packages.llm.base import unwrap_secret
from packages.llm.errors import LLMAuthError
from packages.llm.keys.key_pool import KeyPool, KeySlot


@dataclass(frozen=True, slots=True)
class OrgKeyPolicy:
    """Organization policy controlling BYOK vs shared platform key usage."""

    org_id: str
    allow_byok: bool = True
    require_byok: bool = False
    allow_platform_fallback: bool = True


@dataclass(frozen=True, slots=True)
class BYOKResolution:
    """Resolved API key slot and provenance (byok_user, byok_org, or platform)."""

    slot: KeySlot
    source: str
    org_id: str


class BYOKResolver:
    """Resolves user/org BYOK keys first, falling back to platform pool if allowed."""

    def __init__(self, *, platform_pool: KeyPool | None = None) -> None:
        self._platform_pool = platform_pool or KeyPool()
        self._org_keys: dict[tuple[str, str], KeySlot] = {}
        self._user_keys: dict[tuple[str, str, str], KeySlot] = {}

    def register_org_key(
        self, org_id: str, provider: str, key_id: str, api_key: str | SecretStr
    ) -> None:
        """Register an organization-scoped BYOK key."""
        cleaned = unwrap_secret(api_key)
        if not cleaned:
            raise ValueError("BYOK API key must not be empty")
        sec = api_key if isinstance(api_key, SecretStr) else SecretStr(cleaned)
        self._org_keys[(org_id, provider)] = KeySlot(
            provider=provider, key_id=key_id, secret=sec
        )

    def register_user_key(
        self,
        org_id: str,
        user_id: str,
        provider: str,
        key_id: str,
        api_key: str | SecretStr,
    ) -> None:
        """Register a user-scoped BYOK key bound to org_id."""
        cleaned = unwrap_secret(api_key)
        if not cleaned:
            raise ValueError("BYOK API key must not be empty")
        sec = api_key if isinstance(api_key, SecretStr) else SecretStr(cleaned)
        self._user_keys[(org_id, user_id, provider)] = KeySlot(
            provider=provider, key_id=key_id, secret=sec
        )

    def resolve(
        self,
        *,
        org_id: str,
        provider: str,
        user_id: str | None = None,
        policy: OrgKeyPolicy | None = None,
    ) -> BYOKResolution:
        """Resolve an API key strictly within org_id boundaries."""
        pol = policy or OrgKeyPolicy(org_id=org_id)
        if pol.org_id != org_id:
            raise LLMAuthError(
                "OrgKeyPolicy org_id mismatch", provider=provider, status_code=403
            )

        if pol.allow_byok:
            if user_id is not None and (
                u_slot := self._user_keys.get((org_id, user_id, provider))
            ):
                return BYOKResolution(slot=u_slot, source="byok_user", org_id=org_id)
            if o_slot := self._org_keys.get((org_id, provider)):
                return BYOKResolution(slot=o_slot, source="byok_org", org_id=org_id)

        if pol.require_byok or not pol.allow_platform_fallback:
            raise LLMAuthError(
                f"BYOK key required for org {org_id!r} and provider {provider!r}",
                provider=provider,
                status_code=403,
            )

        plat = self._platform_pool.acquire(provider)
        if plat is None:
            raise LLMAuthError(
                f"No active API key available for provider {provider!r}",
                provider=provider,
                status_code=401,
            )
        return BYOKResolution(slot=plat, source="platform", org_id=org_id)


__all__ = ["BYOKResolution", "BYOKResolver", "OrgKeyPolicy"]
