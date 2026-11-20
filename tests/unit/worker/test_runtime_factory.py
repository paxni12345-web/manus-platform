"""Unit tests for apps.worker.runtime_factory plan policies and wiring."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from apps.worker.runtime_factory import (
    RuntimeFactory,
    get_plan_execution_policy,
    resolve_execution_profile,
)
from packages.config.feature_flags import FeatureFlags
from packages.config.model_catalog import ModelRole
from packages.config.settings import DatabaseSettings, LLMSettings, Settings
from packages.contracts.task import TaskBudget, TaskMode
from packages.llm import MockProvider
from packages.sandbox.providers import FakeProvider


def _test_settings(*, enable_subagents: bool = False) -> Settings:
    return Settings(
        app_env="test",
        db=DatabaseSettings(url="sqlite+aiosqlite:///:memory:"),
        llm=LLMSettings(),
        features=FeatureFlags(subagents=enable_subagents),
    )


def test_resolve_profile_enforces_plan_caps_and_mode_models() -> None:
    """Free plan downgrades deep models/subagents and clamps budgets to plan caps."""
    cfg = _test_settings(enable_subagents=True)
    free_deep = resolve_execution_profile(
        settings=cfg,
        mode=TaskMode.deep,
        user_plan="free",
        budget_override=TaskBudget(
            max_usd=Decimal("50.00"), max_steps=150, max_seconds=7200
        ),
    )
    assert free_deep.user_plan == "free"
    assert free_deep.allow_subagents is False
    assert free_deep.enable_verifier is False
    assert free_deep.budget.max_usd == Decimal("1.00")
    assert free_deep.budget.max_steps == 40
    assert free_deep.budget.max_seconds == 900

    pro_deep = resolve_execution_profile(
        settings=cfg, mode=TaskMode.deep, user_plan="pro"
    )
    assert pro_deep.user_plan == "pro"
    assert pro_deep.allow_subagents is True
    assert pro_deep.enable_verifier is True
    assert pro_deep.budget.max_usd == Decimal("2.50")
    assert pro_deep.executor_model == pro_deep.models[ModelRole.executor]
    assert pro_deep.planner_model == pro_deep.models[ModelRole.planner]
    assert get_plan_execution_policy("unknown-tier").plan_id == "free"


def test_create_bundle_wires_runtime_and_gates_subagent_tool(tmp_path: Path) -> None:
    """Factory creates AgentRuntime with MockProvider/FakeProvider and gates tools."""
    cfg = _test_settings(enable_subagents=True)
    factory = RuntimeFactory(
        settings=cfg,
        llm_provider=MockProvider(["Done."]),
        sandbox_provider=FakeProvider(cfg),
        workspace_base_dir=tmp_path,
    )

    free_bundle = factory.create_bundle(
        task_id="tsk_free", mode=TaskMode.deep, user_plan="free"
    )
    assert free_bundle.runtime.workspace_root == tmp_path / "tsk_free"
    assert "spawn_subagent" not in free_bundle.runtime.tool_registry
    assert free_bundle.context_manager is not None

    team_bundle = factory.create_bundle(
        task_id="tsk_team", mode=TaskMode.deep, user_plan="team"
    )
    assert "spawn_subagent" in team_bundle.runtime.tool_registry
    assert factory.create_runtime(task_id="tsk_rt", mode=TaskMode.fast) is not None
