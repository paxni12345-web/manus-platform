"""Per-task AgentRuntime factory wired from Settings, TaskMode, and user plan.

Callers: apps.worker.runner, apps.worker.main, worker runtime tests.
Constraints: Uses agent_core + context + config/model_catalog; no apps.api imports.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

import packages.agent_core as _ac
import packages.llm as _llm
import packages.sandbox as _sbx
from packages.config.model_catalog import ModelRole, load_model_catalog
from packages.config.settings import DatabaseSettings, Settings, get_settings
from packages.context import ContextManager
from packages.contracts.task import TaskBudget, TaskMode
from packages.observability.cost_tracker import CostTracker
from packages.tools import build_toolset


@dataclass(frozen=True, slots=True)
class PlanExecutionPolicy:
    """Execution caps and capability entitlements for a user billing plan."""

    plan_id: str
    max_usd_cap: Decimal
    max_steps_cap: int
    max_seconds_cap: int
    default_fast_usd: Decimal
    default_deep_usd: Decimal
    allow_deep_models: bool
    allow_subagents: bool


_PLAN_SPECS: Final[dict[str, tuple[str, int, int, str, str, bool]]] = {
    "free": ("1.00", 40, 900, "0.50", "1.00", False),
    "pro": ("5.00", 80, 1800, "1.00", "2.50", True),
    "team": ("15.00", 120, 3600, "2.00", "5.00", True),
    "enterprise": ("50.00", 200, 7200, "3.00", "10.00", True),
}

PLAN_EXECUTION_POLICIES: Final[dict[str, PlanExecutionPolicy]] = {
    k: PlanExecutionPolicy(k, Decimal(c), st, sc, Decimal(f), Decimal(d), ent, ent)
    for k, (c, st, sc, f, d, ent) in _PLAN_SPECS.items()
}


@dataclass(frozen=True, slots=True)
class TaskExecutionProfile:
    """Resolved model routing, budget ceiling, and feature profile for a task."""

    mode: TaskMode
    user_plan: str
    policy: _ac.ModePolicy
    plan_policy: PlanExecutionPolicy
    budget: TaskBudget
    models: dict[ModelRole, str]
    allow_subagents: bool
    enable_verifier: bool
    context_window: int

    @property
    def executor_model(self) -> str:
        return self.models[ModelRole.executor]

    @property
    def planner_model(self) -> str:
        return self.models[ModelRole.planner]


@dataclass(frozen=True, slots=True)
class BuiltTaskRuntime:
    """Constructed AgentRuntime bundled with resolved profile and ContextManager."""

    runtime: _ac.AgentRuntime
    profile: TaskExecutionProfile
    context_manager: ContextManager


def get_plan_execution_policy(plan_id: str | None) -> PlanExecutionPolicy:
    """Look up PlanExecutionPolicy by plan ID, defaulting unknown plans to 'free'."""
    key = (plan_id or "free").strip().lower()
    return PLAN_EXECUTION_POLICIES.get(key, PLAN_EXECUTION_POLICIES["free"])


def _safe_settings(settings: Settings | None = None) -> Settings:
    if settings is not None:
        return settings
    try:
        return get_settings()
    except Exception:
        dsn = "postgresql+asyncpg://manus:manus@localhost:5432/manus"
        return Settings(app_env="test", db=DatabaseSettings(url=dsn))


def resolve_execution_profile(
    *,
    settings: Settings | None = None,
    mode: TaskMode | str = TaskMode.fast,
    user_plan: str | None = "free",
    budget_override: TaskBudget | None = None,
) -> TaskExecutionProfile:
    """Resolve effective role models, limits, and TaskBudget from mode and plan."""
    cfg = _safe_settings(settings)
    tmode = mode if isinstance(mode, TaskMode) else TaskMode(str(mode))
    pol, pp = _ac.get_mode_policy(tmode), get_plan_execution_policy(user_plan)
    src = pol if pp.allow_deep_models else _ac.FAST_MODE_POLICY
    models = {r: src.model_for_role(r, settings=cfg.llm) for r in ModelRole}
    usd = pp.default_deep_usd if tmode == TaskMode.deep else pp.default_fast_usd
    ov = budget_override
    budget = TaskBudget(
        max_usd=min(ov.max_usd if ov else usd, pp.max_usd_cap),
        max_steps=min(ov.max_steps if ov else pol.max_steps, pp.max_steps_cap),
        max_seconds=min(ov.max_seconds if ov else pol.max_seconds, pp.max_seconds_cap),
    )
    try:
        ctx_win = load_model_catalog().get(models[ModelRole.executor]).context_window
    except Exception:
        ctx_win = 200_000
    return TaskExecutionProfile(
        mode=tmode,
        user_plan=pp.plan_id,
        policy=pol,
        plan_policy=pp,
        budget=budget,
        models=models,
        allow_subagents=pol.allows_subagents(cfg.features) and pp.allow_subagents,
        enable_verifier=pol.enable_verifier and pp.allow_deep_models,
        context_window=ctx_win,
    )


class RuntimeFactory:
    """Builds per-task AgentRuntime instances bound to settings, plan, and repos."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        llm_provider: _llm.LLMProvider | None = None,
        sandbox_provider: _sbx.SandboxProvider | None = None,
        redis_client: Any = None,
        uow_factory: Callable[[], Any] | None = None,
        workspace_base_dir: str | Path | None = None,
    ) -> None:
        self._settings = _safe_settings(settings)
        self._llm, self._sbx = llm_provider, sandbox_provider
        self._redis, self._uow_factory = redis_client, uow_factory
        self._workspace_base = Path(workspace_base_dir) if workspace_base_dir else None

    def _resolve_llm(self, override: _llm.LLMProvider | None) -> _llm.LLMProvider:
        if (picked := override or self._llm) is not None:
            return picked
        llm_cfg = self._settings.llm
        primary = str(llm_cfg.primary_provider)
        key_attrs = {
            "anthropic": "anthropic_api_key",
            "gemini": "gemini_api_key",
            "openai-compat": "openai_api_key",
            "openai": "openai_api_key",
        }
        has_key = getattr(llm_cfg, key_attrs.get(primary, ""), None) is not None
        if not has_key and primary not in {"mock", "replay"}:
            if self._settings.app_env == "production":
                raise RuntimeError(
                    f"Primary LLM {primary!r} requires an API key in production"
                )
            return _llm.MockProvider(["Done."])
        reg = _llm.ProviderRegistry(register_builtins=True)
        return reg.create(primary, settings=self._settings)

    def _resolve_sandbox(
        self, override: _sbx.SandboxProvider | None
    ) -> _sbx.SandboxProvider:
        if (picked := override or self._sbx) is not None:
            return picked
        kind = "fake" if self._settings.app_env == "test" else None
        return _sbx.create_provider(kind, settings=self._settings)

    def create_bundle(
        self,
        *,
        task_id: str | None = None,
        mode: TaskMode | str = TaskMode.fast,
        user_plan: str | None = "free",
        budget: TaskBudget | None = None,
        workspace_root: str | Path | None = None,
        llm_provider: _llm.LLMProvider | None = None,
        sandbox_provider: _sbx.SandboxProvider | None = None,
        **extra_deps: Any,
    ) -> BuiltTaskRuntime:
        """Assemble a complete BuiltTaskRuntime for one task run or resume."""
        cfg = self._settings
        prof = resolve_execution_profile(
            settings=cfg, mode=mode, user_plan=user_plan, budget_override=budget
        )
        llm = self._resolve_llm(llm_provider)
        sbx = self._resolve_sandbox(sandbox_provider)
        wb = self._workspace_base
        wdir = (
            Path(workspace_root)
            if workspace_root
            else (wb / task_id if wb and task_id else None)
        )
        ctx_mgr = ContextManager(
            workspace_root=wdir,
            provider=llm,
            context_window=prof.context_window,
            compaction_threshold=cfg.limits.context_compaction_threshold,
        )
        reg = build_toolset(mode=prof.mode, flags=cfg.features)
        if not prof.allow_subagents and "spawn_subagent" in reg:
            reg.unregister("spawn_subagent")
        ev_repo = extra_deps.pop("event_repo", None)
        ev_uow = self._uow_factory if ev_repo is None else None
        em = extra_deps.pop("emitter", None) or _ac.EventEmitter(
            event_repo=ev_repo, uow_factory=ev_uow, redis_client=self._redis
        )
        ckpt = extra_deps.pop("checkpointer", None) or _ac.Checkpointer(
            uow_factory=self._uow_factory, default_keep_last=5
        )
        sbx_mgr = _sbx.SandboxManager(provider=sbx, settings=cfg, wait_ready=False)
        if "org_policy" in extra_deps and "policy_engine" not in extra_deps:
            from packages.agent_core.safety.policy_engine import PolicyEngine
            from packages.contracts.common import TaskId

            extra_deps["policy_engine"] = PolicyEngine(
                extra_deps.pop("org_policy"),
                task_id=TaskId(task_id) if task_id else None,
                emitter=em,
            )
        rt = _ac.AgentRuntime(
            settings=cfg,
            mode=prof.mode,
            workspace_root=wdir,
            llm_provider=llm,
            sandbox_provider=sbx,
            sandbox_manager=sbx_mgr,
            context_builder=_ac.ContextBuilder(
                context_manager=ctx_mgr, workspace_root=wdir
            ),
            tool_registry=reg,
            emitter=em,
            checkpointer=ckpt,
            cost_tracker=extra_deps.pop("cost_tracker", None) or CostTracker(),
            **extra_deps,
        )
        return BuiltTaskRuntime(runtime=rt, profile=prof, context_manager=ctx_mgr)

    def create_runtime(self, **kwargs: Any) -> _ac.AgentRuntime:
        """Convenience helper returning only the configured AgentRuntime."""
        return self.create_bundle(**kwargs).runtime
