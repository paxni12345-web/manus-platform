"""Public package exports for LLM providers, routing, resilience, caching, and client.

Callers: agent_core, evals runner, worker runtime, scripts, and test suites.
Constraints: Re-export barrel only; never triggers provider SDK imports on import.
"""

from packages.llm.base import (
    LLMProvider,
    ProviderCapabilities,
    StreamEvent,
    StreamEventType,
)
from packages.llm.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
    CircuitBreakerRegistry,
    CircuitState,
)
from packages.llm.client import LLMClient
from packages.llm.cost_calculator import (
    CostBreakdownResult,
    CostCalculator,
    calculate_usage_cost,
)
from packages.llm.errors import (
    LLMAuthError,
    LLMBadRequestError,
    LLMConnectionError,
    LLMContextTooLongError,
    LLMError,
    LLMOverloadedError,
    LLMRateLimitedError,
    LLMTimeoutError,
)
from packages.llm.fallback_chain import (
    FallbackAttempt,
    FallbackCandidate,
    FallbackChain,
    FallbackResult,
)
from packages.llm.prompt_cache import (
    CachePlan,
    apply_prompt_cache,
    plan_cache_breakpoints,
)
from packages.llm.providers import MockProvider, ReplayProvider
from packages.llm.proxy_auth import LLMProxyAuth, ProxyAuthError, ProxyTokenClaims
from packages.llm.rate_limiter import RateLimitConfig, RateLimitDecision, RateLimiter
from packages.llm.registry import (
    ProviderRegistry,
    create_default_registry,
    get_default_registry,
    get_provider,
)
from packages.llm.retry import RetryPolicy, retry_async
from packages.llm.router import ModelRouter, RouteSelection, get_router
from packages.llm.routing_policy import RouteCriteria, RoutingDecision, RoutingPolicy
from packages.llm.token_counter import ContextUsageEstimate, TokenCounter
from packages.llm.usage_recorder import UsageRecorder

__all__ = [
    "CachePlan",
    "CircuitBreaker",
    "CircuitBreakerConfig",
    "CircuitBreakerOpenError",
    "CircuitBreakerRegistry",
    "CircuitState",
    "CostBreakdownResult",
    "CostCalculator",
    "ContextUsageEstimate",
    "FallbackAttempt",
    "FallbackCandidate",
    "FallbackChain",
    "FallbackResult",
    "LLMAuthError",
    "LLMBadRequestError",
    "LLMClient",
    "LLMConnectionError",
    "LLMContextTooLongError",
    "LLMError",
    "LLMOverloadedError",
    "LLMProvider",
    "LLMProxyAuth",
    "LLMRateLimitedError",
    "LLMTimeoutError",
    "MockProvider",
    "ModelRouter",
    "ProviderCapabilities",
    "ProviderRegistry",
    "ProxyAuthError",
    "ProxyTokenClaims",
    "RateLimitConfig",
    "RateLimitDecision",
    "RateLimiter",
    "ReplayProvider",
    "RetryPolicy",
    "RouteCriteria",
    "RouteSelection",
    "RoutingDecision",
    "RoutingPolicy",
    "StreamEvent",
    "StreamEventType",
    "TokenCounter",
    "UsageRecorder",
    "apply_prompt_cache",
    "calculate_usage_cost",
    "create_default_registry",
    "get_default_registry",
    "get_provider",
    "get_router",
    "plan_cache_breakpoints",
    "retry_async",
]
