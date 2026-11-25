"""Organization model and provider allowlist enforcement."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ModelNotAllowedError(PermissionError):
    """Raised when an organization attempts to call an unlisted or blocked model."""

    def __init__(self, org_id: str, provider: str, model_id: str, reason: str) -> None:
        self.org_id = org_id
        self.provider = provider
        self.model_id = model_id
        super().__init__(
            f"Model {provider}/{model_id} denied for org={org_id}: {reason}"
        )


class ModelAllowlistPolicy(BaseModel):
    """Allowlist of approved LLM providers and model IDs for an organization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    allowed_providers: frozenset[str] = Field(default_factory=frozenset)
    allowed_models: frozenset[str] = Field(default_factory=frozenset)
    blocked_models: frozenset[str] = Field(default_factory=frozenset)


class ModelAllowlistEnforcer:
    """Enforces per-org model and provider allowlists."""

    def __init__(self) -> None:
        self._policies: dict[str, ModelAllowlistPolicy] = {}

    def set_policy(self, policy: ModelAllowlistPolicy) -> None:
        """Register or update an organization's model allowlist."""
        self._policies[policy.org_id] = policy

    def is_allowed(self, org_id: str, provider: str, model_id: str) -> bool:
        """Return True if provider and model_id are permitted for org_id."""
        try:
            self.enforce(org_id, provider, model_id)
            return True
        except ModelNotAllowedError:
            return False

    def enforce(self, org_id: str, provider: str, model_id: str) -> None:
        """Enforce model allowlist, raising ModelNotAllowedError on denial."""
        policy = self._policies.get(org_id)
        if policy is None:
            raise ModelNotAllowedError(
                org_id, provider, model_id, "no model allowlist configured"
            )
        if model_id in policy.blocked_models:
            raise ModelNotAllowedError(
                org_id, provider, model_id, "model is explicitly blocked"
            )
        if policy.allowed_providers and provider not in policy.allowed_providers:
            raise ModelNotAllowedError(
                org_id, provider, model_id, f"provider {provider!r} not in allowlist"
            )
        if model_id not in policy.allowed_models:
            raise ModelNotAllowedError(
                org_id, provider, model_id, f"model {model_id!r} not in allowlist"
            )
