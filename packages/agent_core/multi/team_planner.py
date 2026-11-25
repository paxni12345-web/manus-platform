"""Team planner that decomposes complex goals into a role DAG or keeps solo mode."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from packages.agent_core.multi.dag_scheduler import DagScheduler
from packages.agent_core.multi.role_registry import RoleRegistry
from packages.contracts.multi import TeamSpec


@dataclass(frozen=True, slots=True)
class TeamPlan:
    """Planning outcome deciding between single-agent execution and a team DAG."""

    use_team: bool
    reason: str
    team_spec: TeamSpec | None = None


class TeamPlanner:
    """Plans multi-agent teams with explicit rationale and trivial-task guardrails."""

    def __init__(
        self,
        *,
        registry: RoleRegistry | None = None,
        min_steps_for_team: int = 4,
        min_complexity_for_team: float = 0.4,
    ) -> None:
        self._registry = registry
        self._min_steps_for_team = min_steps_for_team
        self._min_complexity_for_team = min_complexity_for_team

    def plan(
        self,
        *,
        task_id: str,
        goal: str,
        estimated_steps: int,
        complexity_score: float,
        candidate_roles: list[str] | None = None,
        dependencies: dict[str, list[str]] | None = None,
        total_budget_usd: Decimal = Decimal("2.000000"),
    ) -> TeamPlan:
        """Return a TeamPlan; trivial tasks keep single-agent mode."""
        if (
            estimated_steps < self._min_steps_for_team
            and complexity_score < self._min_complexity_for_team
        ):
            return TeamPlan(
                use_team=False,
                reason=(
                    f"Single-agent mode selected: steps={estimated_steps}, "
                    f"complexity={complexity_score:.2f} below team threshold."
                ),
                team_spec=None,
            )

        roles = list(candidate_roles or ["researcher", "coder", "reviewer"])
        if len(roles) < 2:
            return TeamPlan(
                use_team=False,
                reason="Single-agent mode: fewer than 2 distinct roles required.",
                team_spec=None,
            )

        if self._registry is not None:
            for role_name in roles:
                self._registry.get(role_name)

        deps = dict(dependencies or {})
        if not deps and len(roles) >= 2:
            deps = {roles[-1]: roles[:-1]}

        DagScheduler.validate_dag(roles, deps)

        spec = TeamSpec(
            task_id=task_id,
            goal=goal,
            rationale=(
                f"Multi-agent team justified (steps={estimated_steps}, "
                f"complexity={complexity_score:.2f}) across roles {', '.join(roles)}."
            ),
            roles=roles,
            dependencies=deps,
            total_budget_usd=total_budget_usd,
        )
        return TeamPlan(use_team=True, reason=spec.rationale, team_spec=spec)


__all__ = ["TeamPlan", "TeamPlanner"]
