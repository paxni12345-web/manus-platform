"""Unit tests for packages.agent_core.multi.team_planner."""

from __future__ import annotations

from packages.agent_core.multi.role_registry import RoleRegistry
from packages.agent_core.multi.team_planner import TeamPlanner


def test_trivial_task_keeps_single_agent_mode() -> None:
    """Small/simple tasks must not spawn a multi-agent team."""
    planner = TeamPlanner(registry=RoleRegistry.default())
    plan = planner.plan(
        task_id="tsk_small",
        goal="Fix typo in README",
        estimated_steps=2,
        complexity_score=0.15,
    )
    assert plan.use_team is False
    assert plan.team_spec is None
    assert "Single-agent" in plan.reason


def test_complex_task_builds_valid_team_dag() -> None:
    """Complex multi-step tasks produce a TeamSpec with valid dependencies."""
    planner = TeamPlanner(registry=RoleRegistry.default())
    plan = planner.plan(
        task_id="tsk_big",
        goal="Research, implement, and review billing export",
        estimated_steps=10,
        complexity_score=0.85,
        candidate_roles=["researcher", "coder", "reviewer"],
        dependencies={"coder": ["researcher"], "reviewer": ["coder"]},
    )
    assert plan.use_team is True
    assert plan.team_spec is not None
    assert plan.team_spec.roles == ["researcher", "coder", "reviewer"]
