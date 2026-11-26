"""Consent, org policy, and restricted-category gate before training capture."""

from __future__ import annotations

from dataclasses import dataclass, field

from packages.contracts.mlops import ConsentScope

DEFAULT_FORBIDDEN_CATEGORIES: frozenset[str] = frozenset(
    {
        "pii_unredacted",
        "secrets",
        "credentials",
        "financial_raw",
        "medical_raw",
        "legal_privileged",
        "minor_data",
        "biometric",
        "payment_card",
    }
)


@dataclass(frozen=True, slots=True)
class OrgPolicy:
    """Organization-level training data capture policy."""

    org_id: str
    allow_capture: bool = False
    allowed_scopes: frozenset[ConsentScope] = field(
        default_factory=lambda: frozenset({ConsentScope.training_redacted})
    )
    forbidden_categories: frozenset[str] = DEFAULT_FORBIDDEN_CATEGORIES


@dataclass(frozen=True, slots=True)
class ConsentDecision:
    """Result of evaluating consent, org policy, and category restrictions."""

    allowed: bool
    reason: str
    effective_scope: ConsentScope


class ConsentFilter:
    """Evaluates whether a task/user/org is eligible for trajectory capture."""

    def __init__(
        self,
        *,
        forbidden_categories: frozenset[str] = DEFAULT_FORBIDDEN_CATEGORIES,
    ) -> None:
        self._forbidden = frozenset(c.lower() for c in forbidden_categories)

    def evaluate(
        self,
        *,
        user_scope: ConsentScope,
        org_policy: OrgPolicy,
        categories: tuple[str, ...] = (),
        for_training: bool = True,
    ) -> ConsentDecision:
        """Check user consent, org opt-in policy, and restricted categories."""
        if user_scope == ConsentScope.none:
            return ConsentDecision(False, "user_consent_none", ConsentScope.none)
        if not org_policy.allow_capture:
            return ConsentDecision(False, "org_capture_disabled", ConsentScope.none)
        if user_scope not in org_policy.allowed_scopes:
            return ConsentDecision(False, "scope_not_allowed_by_org", ConsentScope.none)
        if for_training and user_scope == ConsentScope.eval_only:
            return ConsentDecision(False, "eval_only_cannot_train", ConsentScope.none)

        normalized = {c.strip().lower() for c in categories if c.strip()}
        org_forbidden = {c.lower() for c in org_policy.forbidden_categories}
        blocked = normalized & (self._forbidden | org_forbidden)
        if blocked:
            joined = ",".join(sorted(blocked))
            return ConsentDecision(
                False, f"forbidden_category:{joined}", ConsentScope.none
            )
        return ConsentDecision(True, "allowed", user_scope)
