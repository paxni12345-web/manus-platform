"""Per-org and per-user allowlist enforcement for GUI apps, windows, and domains."""

from __future__ import annotations

from fnmatch import fnmatch

from pydantic import BaseModel, ConfigDict


class AllowlistPolicy(BaseModel):
    """Allow/deny rules for GUI applications, window titles, and domains."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed_apps: tuple[str, ...] = ()
    allowed_windows: tuple[str, ...] = ()
    allowed_domains: tuple[str, ...] = ()
    denied_apps: tuple[str, ...] = ()
    denied_domains: tuple[str, ...] = ()


class AllowlistDecision(BaseModel):
    """Result of evaluating an app/window/domain against an allowlist policy."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    reason: str
    matched_rule: str | None = None


def _matches_any(value: str, patterns: tuple[str, ...]) -> str | None:
    """Return the first case-insensitive glob pattern matching value, if any."""
    normalized = value.strip().lower()
    if not normalized:
        return None
    for pattern in patterns:
        if fnmatch(normalized, pattern.strip().lower()):
            return pattern
    return None


class AppAllowlist:
    """Registry and evaluator for org/user GUI application allowlists."""

    def __init__(self, default_policy: AllowlistPolicy | None = None) -> None:
        self._default_policy = default_policy or AllowlistPolicy()
        self._org_policies: dict[str, AllowlistPolicy] = {}
        self._user_policies: dict[tuple[str, str], AllowlistPolicy] = {}

    def set_org_policy(self, org_id: str, policy: AllowlistPolicy) -> None:
        """Register an allowlist policy for an organization."""
        self._org_policies[org_id] = policy

    def set_user_policy(
        self, org_id: str, user_id: str, policy: AllowlistPolicy
    ) -> None:
        """Register a user-specific allowlist override within an organization."""
        self._user_policies[(org_id, user_id)] = policy

    def get_policy(
        self, org_id: str | None = None, user_id: str | None = None
    ) -> AllowlistPolicy:
        """Resolve effective policy (user override > org > default)."""
        if org_id is not None and user_id is not None:
            user_policy = self._user_policies.get((org_id, user_id))
            if user_policy is not None:
                return user_policy
        if org_id is not None:
            org_policy = self._org_policies.get(org_id)
            if org_policy is not None:
                return org_policy
        return self._default_policy

    def check(
        self,
        app_name: str,
        *,
        window_title: str = "",
        domain: str = "",
        org_id: str | None = None,
        user_id: str | None = None,
    ) -> AllowlistDecision:
        """Evaluate whether launching or using an app/window/domain is allowed."""
        policy = self.get_policy(org_id=org_id, user_id=user_id)

        if denied := _matches_any(app_name, policy.denied_apps):
            return AllowlistDecision(
                allowed=False,
                reason=f"Application '{app_name}' is explicitly denied",
                matched_rule=f"denied_apps:{denied}",
            )
        if domain and (denied_dom := _matches_any(domain, policy.denied_domains)):
            return AllowlistDecision(
                allowed=False,
                reason=f"Domain '{domain}' is explicitly denied",
                matched_rule=f"denied_domains:{denied_dom}",
            )

        if policy.allowed_apps:
            matched_app = _matches_any(app_name, policy.allowed_apps)
            if matched_app is None:
                return AllowlistDecision(
                    allowed=False,
                    reason=f"Application '{app_name}' is not in allowed_apps",
                )

        if policy.allowed_windows and window_title:
            matched_win = _matches_any(window_title, policy.allowed_windows)
            if matched_win is None:
                return AllowlistDecision(
                    allowed=False,
                    reason=f"Window '{window_title}' is not in allowed_windows",
                )

        if policy.allowed_domains and domain:
            matched_dom = _matches_any(domain, policy.allowed_domains)
            if matched_dom is None:
                return AllowlistDecision(
                    allowed=False,
                    reason=f"Domain '{domain}' is not in allowed_domains",
                )

        return AllowlistDecision(allowed=True, reason="allowed")
