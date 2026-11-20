"""Unit tests for packages/agent_core/modes.py.

Covers: FAST_MODE_POLICY vs DEEP_MODE_POLICY values, model_for_role overrides,
subagent/feature flag gating, reflection cadence, and budget resolution.
"""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.modes import (
    DEEP_MODE_POLICY,
    FAST_MODE_POLICY,
    MODE_POLICIES,
    get_mode_policy,
    resolve_task_budget,
)
from packages.config.feature_flags import FeatureFlags
from packages.config.limits import (
    DEFAULT_TASK_BUDGET_USD,
    DEFAULT_TASK_MAX_SECONDS,
    DEFAULT_TASK_MAX_STEPS,
    MAX_SUBAGENT_DEPTH,
    MAX_SUBAGENT_PARALLEL,
)
from packages.config.model_catalog import ModelRole, load_model_catalog
from packages.config.settings import LLMSettings
from packages.contracts.task import TaskBudget, TaskMode


def test_fast_vs_deep_mode_policy_values() -> None:
    """Fast and deep policies define expected limits, cadence, and flags."""
    fast = get_mode_policy(TaskMode.fast)
    deep = get_mode_policy("deep")

    assert fast is FAST_MODE_POLICY
    assert deep is DEEP_MODE_POLICY
    assert MODE_POLICIES == {TaskMode.fast: fast, TaskMode.deep: deep}

    assert fast.max_steps == 40
    assert fast.max_seconds == 900
    assert fast.reflection_cadence == 8
    assert fast.require_initial_plan is False
    assert fast.max_plan_steps == 6
    assert fast.enable_verifier is False
    assert fast.enable_subagents is False
    assert fast.max_subagent_depth == 0
    assert fast.max_subagent_parallel == 0
    assert fast.executor_model == fast.model_roles[ModelRole.executor]

    assert deep.max_steps == DEFAULT_TASK_MAX_STEPS
    assert deep.max_seconds == DEFAULT_TASK_MAX_SECONDS
    assert deep.reflection_cadence == 5
    assert deep.require_initial_plan is True
    assert deep.max_plan_steps == 12
    assert deep.enable_verifier is True
    assert deep.enable_subagents is True
    assert deep.max_subagent_depth == MAX_SUBAGENT_DEPTH
    assert deep.max_subagent_parallel == MAX_SUBAGENT_PARALLEL


def test_model_for_role_respects_mode_and_settings() -> None:
    """Deep mode honors settings; fast mode keeps fast defaults except summarizer."""
    settings = LLMSettings(
        default_planner_model="gemini-2.5-pro",
        default_executor_model="gemini-2.5-pro",
        default_summarizer_model="claude-sonnet-4-6",
        default_judge_model="claude-opus-4-6",
    )
    catalog = load_model_catalog()

    # Fast mode preserves claude-sonnet-4-6 for planner/executor/judge
    assert (
        FAST_MODE_POLICY.model_for_role(ModelRole.planner, settings=settings)
        == "claude-sonnet-4-6"
    )
    assert (
        FAST_MODE_POLICY.model_for_role(ModelRole.executor, settings=settings)
        == "claude-sonnet-4-6"
    )
    assert (
        FAST_MODE_POLICY.model_for_role(ModelRole.judge, settings=settings)
        == "claude-sonnet-4-6"
    )
    assert (
        FAST_MODE_POLICY.model_for_role(ModelRole.summarizer, settings=settings)
        == "claude-sonnet-4-6"
    )

    # Deep mode applies settings overrides and resolves ModelInfo cleanly
    assert (
        DEEP_MODE_POLICY.model_for_role(ModelRole.planner, settings=settings)
        == "gemini-2.5-pro"
    )
    info = DEEP_MODE_POLICY.model_info_for_role(
        "planner", catalog=catalog, settings=settings
    )
    assert info.id == "gemini-2.5-pro"


def test_subagent_gating_reflection_and_budget_resolution() -> None:
    """FeatureFlags disable subagents, cadence triggers cleanly, and budgets resolve."""
    assert FAST_MODE_POLICY.allows_subagents() is False
    assert DEEP_MODE_POLICY.allows_subagents() is True
    assert DEEP_MODE_POLICY.allows_subagents(FeatureFlags(subagents=False)) is False

    assert FAST_MODE_POLICY.should_reflect(step_seq=0) is False
    assert FAST_MODE_POLICY.should_reflect(step_seq=8) is True
    assert FAST_MODE_POLICY.should_reflect(step_seq=7) is False
    assert FAST_MODE_POLICY.should_reflect(step_seq=7, had_error=True) is True
    assert DEEP_MODE_POLICY.should_reflect(step_seq=5) is True

    fast_budget = resolve_task_budget(TaskMode.fast)
    assert fast_budget == TaskBudget(
        max_usd=DEFAULT_TASK_BUDGET_USD, max_steps=40, max_seconds=900
    )

    override = TaskBudget(max_usd=Decimal("3.50"), max_steps=120, max_seconds=3600)
    assert resolve_task_budget(TaskMode.fast, override) == override
