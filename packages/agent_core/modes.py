"""Execution mode policies (fast vs deep) controlling limits, reflection, and roles.

Callers: Agent runtime, planner, reflector, verifier, and subagent manager.
Constraints: Pure policy lookup backed by config limits, model_catalog, and flags.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field

from packages.config.feature_flags import FeatureFlags
from packages.config.limits import (
    DEFAULT_TASK_BUDGET_USD,
    DEFAULT_TASK_MAX_SECONDS,
    DEFAULT_TASK_MAX_STEPS,
    MAX_SUBAGENT_DEPTH,
    MAX_SUBAGENT_PARALLEL,
)
from packages.config.model_catalog import (
    ModelCatalog,
    ModelInfo,
    ModelRole,
    load_model_catalog,
)
from packages.config.settings import LLMSettings
from packages.contracts.common import Money
from packages.contracts.task import TaskBudget, TaskMode


class ModePolicy(BaseModel):
    """Immutable execution policy governing step budgets, cadence, and role models."""

    model_config = ConfigDict(frozen=True)

    mode: TaskMode
    max_steps: int = Field(gt=0)
    max_usd: Money = DEFAULT_TASK_BUDGET_USD
    max_seconds: int = Field(default=DEFAULT_TASK_MAX_SECONDS, gt=0)
    reflection_cadence: int = Field(gt=0)
    reflect_on_error: bool = True
    require_initial_plan: bool = False
    max_plan_steps: int = Field(default=12, gt=0)
    enable_verifier: bool = False
    enable_subagents: bool = False
    max_subagent_depth: int = Field(default=0, ge=0)
    max_subagent_parallel: int = Field(default=0, ge=0)
    default_model_role: ModelRole = ModelRole.executor
    model_roles: dict[ModelRole, str]

    @property
    def executor_model(self) -> str:
        """Return default executor model ID for this execution mode."""
        return self.model_roles[ModelRole.executor]

    def to_budget(self, override: TaskBudget | None = None) -> TaskBudget:
        """Return explicit override budget or a TaskBudget derived from this mode."""
        if override is not None:
            return override.model_copy(deep=True)
        return TaskBudget(
            max_usd=self.max_usd,
            max_steps=self.max_steps,
            max_seconds=self.max_seconds,
        )

    def model_for_role(
        self,
        role: ModelRole | str,
        *,
        settings: LLMSettings | None = None,
    ) -> str:
        """Resolve the preferred model ID for an agent role under this mode."""
        target_role = ModelRole(str(role))
        if settings is not None:
            configured = getattr(settings, f"default_{target_role.value}_model", None)
            if isinstance(configured, str) and configured.strip():
                if self.mode == TaskMode.deep or target_role == ModelRole.summarizer:
                    return configured
        return self.model_roles[target_role]

    def model_info_for_role(
        self,
        role: ModelRole | str,
        *,
        catalog: ModelCatalog | None = None,
        settings: LLMSettings | None = None,
    ) -> ModelInfo:
        """Return ModelInfo metadata from model_catalog for the requested role."""
        resolved_catalog = catalog if catalog is not None else load_model_catalog()
        model_id = self.model_for_role(role, settings=settings)
        return resolved_catalog.get(model_id)

    def allows_subagents(self, flags: FeatureFlags | None = None) -> bool:
        """Return True only if both this mode and feature flags enable subagents."""
        if not self.enable_subagents:
            return False
        if flags is not None:
            return flags.is_enabled("subagents", mode=self.mode)
        return True

    def should_reflect(self, step_seq: int, *, had_error: bool = False) -> bool:
        """Return True when the loop should trigger reflection after a step."""
        if had_error and self.reflect_on_error:
            return True
        return step_seq > 0 and (step_seq % self.reflection_cadence == 0)


FAST_MODE_POLICY: Final[ModePolicy] = ModePolicy(
    mode=TaskMode.fast,
    max_steps=40,
    max_usd=DEFAULT_TASK_BUDGET_USD,
    max_seconds=900,
    reflection_cadence=8,
    reflect_on_error=True,
    require_initial_plan=False,
    max_plan_steps=6,
    enable_verifier=False,
    enable_subagents=False,
    max_subagent_depth=0,
    max_subagent_parallel=0,
    default_model_role=ModelRole.executor,
    model_roles={
        ModelRole.planner: "claude-sonnet-4-6",
        ModelRole.executor: "claude-sonnet-4-6",
        ModelRole.summarizer: "claude-haiku-4-5",
        ModelRole.judge: "claude-sonnet-4-6",
    },
)

DEEP_MODE_POLICY: Final[ModePolicy] = ModePolicy(
    mode=TaskMode.deep,
    max_steps=DEFAULT_TASK_MAX_STEPS,
    max_usd=DEFAULT_TASK_BUDGET_USD,
    max_seconds=DEFAULT_TASK_MAX_SECONDS,
    reflection_cadence=5,
    reflect_on_error=True,
    require_initial_plan=True,
    max_plan_steps=12,
    enable_verifier=True,
    enable_subagents=True,
    max_subagent_depth=MAX_SUBAGENT_DEPTH,
    max_subagent_parallel=MAX_SUBAGENT_PARALLEL,
    default_model_role=ModelRole.executor,
    model_roles={
        ModelRole.planner: "claude-opus-4-6",
        ModelRole.executor: "claude-sonnet-4-6",
        ModelRole.summarizer: "claude-haiku-4-5",
        ModelRole.judge: "claude-opus-4-6",
    },
)

MODE_POLICIES: Final[dict[TaskMode, ModePolicy]] = {
    TaskMode.fast: FAST_MODE_POLICY,
    TaskMode.deep: DEEP_MODE_POLICY,
}


def get_mode_policy(mode: TaskMode | str) -> ModePolicy:
    """Return the ModePolicy matching TaskMode ('fast' or 'deep')."""
    return MODE_POLICIES[TaskMode(str(mode))]


def resolve_task_budget(
    mode: TaskMode | str,
    override: TaskBudget | None = None,
) -> TaskBudget:
    """Resolve effective TaskBudget from TaskMode and optional user budget override."""
    return get_mode_policy(mode).to_budget(override)


def resolve_extended_mode(mode: str) -> Any:
    """Resolve ExtendedModeSpec from agent_core.modes_ext (research/code/data/etc.)."""
    from packages.agent_core.modes_ext import get_extended_mode_spec

    return get_extended_mode_spec(mode)


__all__ = [
    "DEEP_MODE_POLICY",
    "FAST_MODE_POLICY",
    "MODE_POLICIES",
    "ModePolicy",
    "get_mode_policy",
    "resolve_extended_mode",
    "resolve_task_budget",
]
