"""Organization AI acceptable-use policy acceptance and category enforcement."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


class AiUsagePolicyError(PermissionError):
    """Raised when a user has not accepted the policy or hits a prohibited use."""


class AiUsagePolicy(BaseModel):
    """Organization AI usage terms and prohibited task categories."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    version: int = Field(default=1, ge=1)
    policy_text: str
    prohibited_categories: frozenset[str] = Field(default_factory=frozenset)


class PolicyAcceptance(BaseModel):
    """Record of a user accepting a specific AI usage policy version."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    user_id: str
    version: int
    accepted_at: datetime


class AiUsagePolicyEnforcer:
    """Requires explicit user acceptance and blocks prohibited task categories."""

    def __init__(self) -> None:
        self._policies: dict[str, AiUsagePolicy] = {}
        self._acceptances: dict[tuple[str, str], PolicyAcceptance] = {}

    def set_policy(self, policy: AiUsagePolicy) -> None:
        """Publish or update an organization's AI usage policy."""
        self._policies[policy.org_id] = policy

    def accept_policy(
        self,
        org_id: str,
        user_id: str,
        version: int,
        *,
        now: datetime | None = None,
    ) -> PolicyAcceptance:
        """Record user acceptance for the current policy version."""
        policy = self._policies.get(org_id)
        if policy is None:
            raise AiUsagePolicyError(f"No AI usage policy configured for org={org_id}")
        if version != policy.version:
            raise AiUsagePolicyError(
                f"Expected policy version {policy.version}, got {version}"
            )
        ts = now or datetime.now(UTC)
        ack = PolicyAcceptance(
            org_id=org_id, user_id=user_id, version=version, accepted_at=ts
        )
        self._acceptances[(org_id, user_id)] = ack
        return ack

    def enforce_usage(
        self,
        org_id: str,
        user_id: str,
        *,
        category: str | None = None,
    ) -> None:
        """Verify user accepted the latest policy and category is not prohibited."""
        policy = self._policies.get(org_id)
        if policy is None:
            raise AiUsagePolicyError(f"No AI usage policy configured for org={org_id}")
        ack = self._acceptances.get((org_id, user_id))
        if ack is None or ack.version != policy.version:
            raise AiUsagePolicyError(
                f"User {user_id!r} must accept AI usage policy v{policy.version}"
            )
        if category is not None and category in policy.prohibited_categories:
            raise AiUsagePolicyError(
                f"Category {category!r} is prohibited by AI usage policy"
            )
