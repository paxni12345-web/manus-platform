"""Config-driven model routing policy based on role, mode, context size, and budget.

Callers: packages/llm/router.py, packages/llm/client.py, and unit tests.
Constraints: Uses ModelCatalog Decimal pricing and context windows; zero upper deps.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.config.model_catalog import (
    ModelCatalog,
    ModelInfo,
    ModelProvider,
    ModelRole,
    load_model_catalog,
)
from packages.config.settings import LLMSettings
from packages.contracts.task import TaskMode

DEFAULT_LOW_BUDGET_USD: Final[Decimal] = Decimal("0.05")
_DEFAULT_PROVIDER_ORDER: Final[tuple[ModelProvider, ...]] = (
    ModelProvider.anthropic,
    ModelProvider.gemini,
    ModelProvider.openai_compat,
)

MODE_ROLE_DEFAULTS: Final[dict[TaskMode, dict[ModelRole, str]]] = {
    TaskMode.fast: {
        ModelRole.planner: "claude-sonnet-4-6",
        ModelRole.executor: "claude-sonnet-4-6",
        ModelRole.summarizer: "claude-haiku-4-5",
        ModelRole.judge: "claude-sonnet-4-6",
    },
    TaskMode.deep: {
        ModelRole.planner: "claude-opus-4-6",
        ModelRole.executor: "claude-sonnet-4-6",
        ModelRole.summarizer: "claude-haiku-4-5",
        ModelRole.judge: "claude-opus-4-6",
    },
}


class RouteCriteria(BaseModel):
    """Normalized request attributes evaluated by RoutingPolicy rules."""

    model_config = ConfigDict(frozen=True)

    role: ModelRole = ModelRole.executor
    mode: TaskMode = TaskMode.fast
    estimated_tokens: int = Field(default=0, ge=0)
    remaining_budget_usd: Decimal | None = None
    require_tools: bool = False
    require_vision: bool = False
    preferred_provider: ModelProvider | None = None
    explicit_model: str | None = None


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    """Selected primary model and ordered cross-provider fallback sequence."""

    model_info: ModelInfo
    fallback_chain: tuple[ModelInfo, ...]
    role: ModelRole
    mode: TaskMode
    reason: str


def _blended_price(model: ModelInfo) -> Decimal:
    return model.price_in_per_mtok + model.price_out_per_mtok


def _supports_criteria(
    model: ModelInfo, req_tools: bool, req_vision: bool, min_context: int
) -> bool:
    if (req_tools and not model.supports_tools) or (
        req_vision and not model.supports_vision
    ):
        return False
    return model.context_window >= min_context


def _provider_rank(provider: ModelProvider, primary_provider: ModelProvider) -> int:
    order = [primary_provider] + [
        p for p in _DEFAULT_PROVIDER_ORDER if p != primary_provider
    ]
    return order.index(provider) if provider in order else len(order)


class RoutingPolicy:
    """Evaluates role, mode, context length, and budget constraints on ModelCatalog."""

    def __init__(
        self,
        *,
        catalog: ModelCatalog | None = None,
        settings: LLMSettings | None = None,
        low_budget_threshold_usd: Decimal = DEFAULT_LOW_BUDGET_USD,
        context_headroom_ratio: float = 0.85,
    ) -> None:
        if not 0.1 <= context_headroom_ratio <= 1.0:
            raise ValueError("context_headroom_ratio must be in [0.1, 1.0]")
        self._catalog = catalog or load_model_catalog()
        self._settings = settings
        self._low_budget_usd = low_budget_threshold_usd
        self._headroom = context_headroom_ratio

    @property
    def catalog(self) -> ModelCatalog:
        """Return the ModelCatalog bound to this policy."""
        return self._catalog

    def _effective_provider(self, criteria: RouteCriteria) -> ModelProvider | None:
        if criteria.preferred_provider is not None:
            return criteria.preferred_provider
        if self._settings is not None:
            raw = getattr(self._settings, "primary_provider", None)
            if isinstance(raw, str) and raw != ModelProvider.anthropic.value:
                return ModelProvider(raw)
        return None

    def _settings_model_id(self, role: ModelRole) -> str | None:
        if self._settings is None:
            return None
        attr = f"default_{role.value}_model"
        explicit = attr in self._settings.model_fields_set
        provider_changed = self._settings.primary_provider != "anthropic"
        if not (explicit or provider_changed):
            return None
        val = getattr(self._settings, attr, None)
        return str(val) if isinstance(val, str) and val in self._catalog else None

    def _pick_base_model(
        self,
        criteria: RouteCriteria,
        pool: Sequence[ModelInfo],
        pref_provider: ModelProvider | None,
    ) -> tuple[ModelInfo, str]:
        if criteria.explicit_model and criteria.explicit_model in self._catalog:
            chosen = self._catalog.get(criteria.explicit_model)
            if chosen in pool:
                return chosen, "explicit_model"
        if pref_provider is None and (cfg_id := self._settings_model_id(criteria.role)):
            cfg_model = self._catalog.get(cfg_id)
            if cfg_model in pool:
                return cfg_model, f"settings:{criteria.role.value}"
        if pref_provider is not None:
            for item in pool:
                if item.provider == pref_provider and criteria.role in item.role_tags:
                    return item, f"provider:{pref_provider.value}"
        mode_id = MODE_ROLE_DEFAULTS[criteria.mode][criteria.role]
        for item in pool:
            if item.id == mode_id:
                return item, f"mode:{criteria.mode.value}:{criteria.role.value}"
        for item in pool:
            if criteria.role in item.role_tags:
                return item, f"role:{criteria.role.value}"
        return pool[0], "catalog_fallback"

    def evaluate(self, criteria: RouteCriteria) -> RoutingDecision:
        """Select optimal primary model and cross-provider fallbacks for criteria."""
        models = self._catalog.list_models()
        rt, rv, mc = (
            criteria.require_tools,
            criteria.require_vision,
            criteria.estimated_tokens,
        )
        capable = (
            [m for m in models if _supports_criteria(m, rt, rv, mc)]
            or [m for m in models if _supports_criteria(m, rt, rv, 0)]
            or list(models)
        )

        pref_provider = self._effective_provider(criteria)
        primary, reason = self._pick_base_model(criteria, capable, pref_provider)

        safe_limit = int(primary.context_window * self._headroom)
        if mc > safe_limit:
            wider = [m for m in capable if m.context_window >= mc]
            pool = [m for m in wider if criteria.role in m.role_tags] or wider
            if pool:
                primary = min(
                    pool, key=lambda m: (_blended_price(m), -m.context_window)
                )
                reason = f"{reason}+long_context"

        if (
            criteria.remaining_budget_usd is not None
            and criteria.remaining_budget_usd <= self._low_budget_usd
        ):
            budget_pool = [
                m
                for m in capable
                if m.context_window >= mc
                and (criteria.role in m.role_tags or m.id == primary.id)
            ] or capable
            cheapest = min(budget_pool, key=_blended_price)
            if _blended_price(cheapest) < _blended_price(primary):
                primary = cheapest
                reason = f"{reason}+low_budget"

        others = sorted(
            (m for m in capable if m.id != primary.id),
            key=lambda m: (
                0 if m.provider != primary.provider else 1,
                0 if criteria.role in m.role_tags else 1,
                _provider_rank(m.provider, primary.provider),
                _blended_price(m),
            ),
        )
        return RoutingDecision(
            primary, tuple(others), criteria.role, criteria.mode, reason
        )


__all__ = [
    "DEFAULT_LOW_BUDGET_USD",
    "MODE_ROLE_DEFAULTS",
    "RouteCriteria",
    "RoutingDecision",
    "RoutingPolicy",
]
