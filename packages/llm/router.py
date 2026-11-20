"""Model router resolving role, task mode, context length, and budget decisions.

Callers: packages/llm/client.py, packages/llm/__init__.py, and agent callers.
Constraints: Delegates rules to RoutingPolicy and uses ModelCatalog Decimal metadata.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from packages.config.model_catalog import (
    ModelCatalog,
    ModelInfo,
    ModelProvider,
    ModelRole,
    load_model_catalog,
)
from packages.config.settings import LLMSettings, Settings
from packages.contracts.llm import ImageBlock, LLMRequest
from packages.contracts.task import TaskMode
from packages.llm.routing_policy import RouteCriteria, RoutingPolicy
from packages.llm.token_counter import TokenCounter


@dataclass(frozen=True, slots=True)
class RouteSelection:
    """Resolved primary model, provider name, fallbacks, and selection metadata."""

    model_id: str
    provider: str
    model_info: ModelInfo
    fallback_models: tuple[ModelInfo, ...]
    role: ModelRole
    mode: TaskMode
    estimated_tokens: int
    reason: str


def _detect_request_capabilities(request: LLMRequest) -> tuple[bool, bool]:
    needs_tools = bool(request.tools)
    needs_vision = any(
        isinstance(block, ImageBlock)
        for msg in request.messages
        for block in msg.content
    )
    return needs_tools, needs_vision


def _coerce_llm_settings(
    settings: LLMSettings | Settings | None,
) -> LLMSettings | None:
    if settings is None:
        return None
    inner = getattr(settings, "llm", settings)
    return inner if isinstance(inner, LLMSettings) else None


class ModelRouter:
    """Routes LLM requests to optimal catalog models and cross-provider fallbacks."""

    def __init__(
        self,
        *,
        policy: RoutingPolicy | None = None,
        catalog: ModelCatalog | None = None,
        settings: LLMSettings | Settings | None = None,
        token_counter: TokenCounter | None = None,
    ) -> None:
        llm_cfg = _coerce_llm_settings(settings)
        self._catalog = catalog or (policy.catalog if policy else load_model_catalog())
        self._policy = policy or RoutingPolicy(catalog=self._catalog, settings=llm_cfg)
        self._counter = token_counter or TokenCounter(catalog=self._catalog)

    @property
    def catalog(self) -> ModelCatalog:
        """Return the ModelCatalog used by this router."""
        return self._catalog

    @property
    def policy(self) -> RoutingPolicy:
        """Return the underlying RoutingPolicy."""
        return self._policy

    def select(
        self,
        request_or_tokens: LLMRequest | int = 0,
        *,
        role: ModelRole | str = ModelRole.executor,
        mode: TaskMode | str = TaskMode.fast,
        remaining_budget_usd: Decimal | None = None,
        require_tools: bool | None = None,
        require_vision: bool | None = None,
        preferred_provider: ModelProvider | str | None = None,
        explicit_model: str | None = None,
    ) -> RouteSelection:
        """Choose primary ModelInfo and fallbacks from request, role, mode, budget."""
        if isinstance(request_or_tokens, LLMRequest):
            req = request_or_tokens
            est_tokens = self._counter.estimate_request(req)
            req_tools, req_vision = _detect_request_capabilities(req)
            tools_needed = req_tools if require_tools is None else require_tools
            vision_needed = req_vision if require_vision is None else require_vision
        else:
            est_tokens = max(0, int(request_or_tokens))
            tools_needed = bool(require_tools)
            vision_needed = bool(require_vision)

        pref = (
            ModelProvider(
                "openai-compat"
                if preferred_provider == "openai_compat"
                else str(preferred_provider)
            )
            if preferred_provider is not None
            else None
        )
        criteria = RouteCriteria(
            role=ModelRole(str(role)),
            mode=TaskMode(str(mode)),
            estimated_tokens=est_tokens,
            remaining_budget_usd=remaining_budget_usd,
            require_tools=tools_needed,
            require_vision=vision_needed,
            preferred_provider=pref,
            explicit_model=explicit_model,
        )
        decision = self._policy.evaluate(criteria)
        return RouteSelection(
            model_id=decision.model_info.id,
            provider=decision.model_info.provider.value,
            model_info=decision.model_info,
            fallback_models=decision.fallback_chain,
            role=decision.role,
            mode=decision.mode,
            estimated_tokens=est_tokens,
            reason=decision.reason,
        )

    def model_for_role(
        self,
        role: ModelRole | str,
        *,
        mode: TaskMode | str = TaskMode.fast,
        estimated_tokens: int = 0,
        remaining_budget_usd: Decimal | None = None,
    ) -> str:
        """Convenience helper returning only the selected model ID string."""
        return self.select(
            estimated_tokens,
            role=role,
            mode=mode,
            remaining_budget_usd=remaining_budget_usd,
        ).model_id


def get_router(
    settings: LLMSettings | Settings | None = None,
    *,
    catalog: ModelCatalog | None = None,
) -> ModelRouter:
    """Build a ModelRouter bound to optional settings and model catalog."""
    return ModelRouter(catalog=catalog, settings=settings)


__all__ = [
    "ModelRouter",
    "RouteSelection",
    "get_router",
]
