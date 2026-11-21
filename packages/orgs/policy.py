"""Read-only Organization Policy evaluator for tools, domains, budgets, and approvals.

Callers: agent_core/safety/policy_engine.py, tools/executor.py, and API services.
Constraints: Deny always beats allow; empty policy defaults to safe deny; <= 280 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.common import Money
from packages.contracts.org import OrgPolicy
from packages.contracts.tool import RiskLevel


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    """Result of evaluating an OrgPolicy check."""

    allowed: bool
    requires_approval: bool = False
    reason: str = ""


class PolicyEvaluator:
    """Stateless evaluator for OrgPolicy rules (read-only)."""

    def __init__(self, policy: OrgPolicy | None = None) -> None:
        self._policy = policy or OrgPolicy()

    @property
    def policy(self) -> OrgPolicy:
        """Return the underlying OrgPolicy."""
        return self._policy

    def check_tool(
        self,
        tool_name: str,
        risk_level: RiskLevel = RiskLevel.low,
    ) -> PolicyDecision:
        """Evaluate tool execution: denied_tools wins; empty allowed_tools denies."""
        normalized = tool_name.strip()
        if not normalized:
            return PolicyDecision(allowed=False, reason="empty tool name")
        if normalized in self._policy.denied_tools:
            return PolicyDecision(
                allowed=False,
                reason=f"tool '{normalized}' is explicitly denied by org policy",
            )
        if not self._policy.allowed_tools:
            return PolicyDecision(
                allowed=False,
                reason="org policy has no allowed tools configured (safe default deny)",
            )
        if normalized not in self._policy.allowed_tools:
            return PolicyDecision(
                allowed=False,
                reason=f"tool '{normalized}' is not in org policy allowlist",
            )
        needs_approval = risk_level.value in {
            r.strip().lower() for r in self._policy.require_approval_for
        }
        return PolicyDecision(allowed=True, requires_approval=needs_approval)

    def check_domain(self, domain: str) -> PolicyDecision:
        """Evaluate outbound domain access: empty allowed_domains denies by default."""
        normalized = domain.strip().lower()
        if not normalized:
            return PolicyDecision(allowed=False, reason="empty domain")
        if not self._policy.allowed_domains:
            return PolicyDecision(
                allowed=False,
                reason="org policy has no allowed egress domains configured",
            )
        allowed = self._policy.is_domain_allowed(normalized)
        return PolicyDecision(
            allowed=allowed,
            reason="" if allowed else f"domain '{normalized}' is not in allowlist",
        )

    def check_budget(self, requested_usd: Money) -> PolicyDecision:
        """Check whether requested task budget fits within org max_budget_per_task."""
        cap = self._policy.max_budget_per_task
        if cap is None:
            return PolicyDecision(allowed=True)
        if requested_usd > cap:
            return PolicyDecision(
                allowed=False,
                reason=f"requested budget {requested_usd} exceeds org cap {cap}",
            )
        return PolicyDecision(allowed=True)

    @property
    def retention_days(self) -> int:
        """Return configured data retention window in days."""
        return self._policy.retention_days


__all__ = ["PolicyDecision", "PolicyEvaluator"]
