"""OrgPolicy enforcement engine at tool dispatch emitting PolicyDenied events.

Callers: agent_core/tool_dispatcher.py, agent_core/safety/__init__.py.
Constraints: Uses PolicyEvaluator from packages.orgs.policy (read-only).
"""

from __future__ import annotations

from packages.contracts.common import Money, TaskId
from packages.contracts.events.base import EventType
from packages.contracts.events.ext import PolicyDenied as PolicyDeniedEventPayload
from packages.contracts.org import OrgPolicy
from packages.contracts.tool import EventEmitterPort, RiskLevel
from packages.orgs.policy import PolicyDecision, PolicyEvaluator


class PolicyEngine:
    """Enforce OrgPolicy rules on tool calls, domains, and budgets."""

    def __init__(
        self,
        policy: OrgPolicy | None = None,
        *,
        task_id: TaskId | None = None,
        emitter: EventEmitterPort | None = None,
    ) -> None:
        self._evaluator = PolicyEvaluator(policy)
        self._task_id = task_id
        self._emitter = emitter

    @property
    def evaluator(self) -> PolicyEvaluator:
        """Return underlying read-only PolicyEvaluator."""
        return self._evaluator

    async def authorize_tool(
        self,
        tool_name: str,
        *,
        risk_level: RiskLevel = RiskLevel.low,
    ) -> PolicyDecision:
        """Check tool authorization and emit PolicyDenied event if blocked."""
        decision = self._evaluator.check_tool(tool_name, risk_level=risk_level)
        if not decision.allowed and self._emitter is not None and self._task_id:
            payload = PolicyDeniedEventPayload(
                tool=tool_name,
                reason=decision.reason or "denied by organization policy",
            ).model_dump(mode="json")
            await self._emitter.emit(self._task_id, EventType.policy_denied, payload)
        return decision

    def authorize_domain(self, domain: str) -> PolicyDecision:
        """Check outbound domain allowlist."""
        return self._evaluator.check_domain(domain)

    def authorize_budget(self, requested_usd: Money) -> PolicyDecision:
        """Check task budget against org maximum."""
        return self._evaluator.check_budget(requested_usd)
