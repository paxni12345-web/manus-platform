"""Prompt cache breakpoint planner keeping static prefixes stable within provider caps.

Callers: packages/llm/client.py and prompt-caching unit/integration tests.
Constraints: Enforces <= provider max breakpoints (Anthropic cap = 4); zero upper deps.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Final

from packages.contracts.llm import LLMRequest
from packages.llm.base import LLMProvider, ProviderCapabilities

DEFAULT_MAX_BREAKPOINTS: Final[int] = 4
PROVIDER_MAX_BREAKPOINTS: Final[dict[str, int]] = {
    "anthropic": 4,
    "mock": 4,
    "replay": 4,
    "gemini": 1,
    "openai-compat": 0,
    "openai": 0,
}


@dataclass(frozen=True, slots=True)
class CachePlan:
    """Calculated cache breakpoint placement and prefix stability digest."""

    provider: str
    breakpoints: tuple[int, ...]
    system_cached: bool
    tools_cached: bool
    max_total_breakpoints: int
    dropped_breakpoints: tuple[int, ...]
    prefix_digest: str


def max_breakpoints_for_provider(
    provider: str | LLMProvider | ProviderCapabilities | None,
) -> int:
    """Return maximum explicit cache breakpoints supported by provider."""
    if provider is None:
        return DEFAULT_MAX_BREAKPOINTS
    if isinstance(provider, ProviderCapabilities):
        return DEFAULT_MAX_BREAKPOINTS if provider.supports_prompt_cache else 0
    if isinstance(provider, LLMProvider):
        caps = provider.capabilities
        if not caps.supports_prompt_cache:
            return 0
        return PROVIDER_MAX_BREAKPOINTS.get(provider.name, DEFAULT_MAX_BREAKPOINTS)
    name = "openai-compat" if provider == "openai_compat" else str(provider)
    return PROVIDER_MAX_BREAKPOINTS.get(name, 0)


def compute_cache_prefix_digest(
    request: LLMRequest,
    *,
    prefix_end_index: int | None = None,
) -> str:
    """Compute SHA-256 digest covering system prompt, tools, and cached prefix."""
    hasher = hashlib.sha256()
    hasher.update(request.system.encode("utf-8"))
    for tool in request.tools:
        hasher.update(tool.model_dump_json().encode("utf-8"))
    end = prefix_end_index
    if end is None:
        end = max(request.cache_breakpoints) if request.cache_breakpoints else -1
    if end >= 0 and request.messages:
        for msg in request.messages[: end + 1]:
            hasher.update(msg.model_dump_json().encode("utf-8"))
    return hasher.hexdigest()


def plan_cache_breakpoints(
    request: LLMRequest,
    *,
    provider: str | LLMProvider | ProviderCapabilities | None = "anthropic",
    cache_system: bool = True,
    cache_tools: bool = True,
    tail_uncached_messages: int = 2,
    max_total_breakpoints: int | None = None,
) -> CachePlan:
    """Select sorted cache_breakpoints within provider limits keeping prefix stable."""
    prov_name = (
        provider.name
        if isinstance(provider, LLMProvider)
        else (str(provider) if isinstance(provider, str) else "custom")
    )
    cap = max_breakpoints_for_provider(provider)
    if max_total_breakpoints is not None:
        cap = min(cap, max(0, max_total_breakpoints))

    if cap <= 0:
        digest = compute_cache_prefix_digest(request, prefix_end_index=-1)
        return CachePlan(
            provider=prov_name,
            breakpoints=(),
            system_cached=False,
            tools_cached=False,
            max_total_breakpoints=cap,
            dropped_breakpoints=tuple(sorted(set(request.cache_breakpoints))),
            prefix_digest=digest,
        )

    used = 0
    sys_cached = bool(cache_system and request.system.strip() and used < cap)
    if sys_cached:
        used += 1
    tools_cached = bool(cache_tools and request.tools and used < cap)
    if tools_cached:
        used += 1
    msg_budget = max(0, cap - used)

    n_msgs = len(request.messages)
    existing = sorted({i for i in request.cache_breakpoints if 0 <= i < n_msgs})
    candidates = list(existing)
    if n_msgs > max(1, tail_uncached_messages):
        hist_idx = n_msgs - 1 - tail_uncached_messages
        if 0 <= hist_idx < n_msgs and hist_idx not in candidates:
            candidates.append(hist_idx)
    candidates.sort()

    selected = tuple(candidates[:msg_budget])
    dropped = tuple(i for i in candidates if i not in selected)
    end_idx = selected[-1] if selected else -1
    digest = compute_cache_prefix_digest(request, prefix_end_index=end_idx)
    return CachePlan(
        provider=prov_name,
        breakpoints=selected,
        system_cached=sys_cached,
        tools_cached=tools_cached,
        max_total_breakpoints=cap,
        dropped_breakpoints=dropped,
        prefix_digest=digest,
    )


def apply_prompt_cache(
    request: LLMRequest,
    *,
    provider: str | LLMProvider | ProviderCapabilities | None = "anthropic",
    cache_system: bool = True,
    cache_tools: bool = True,
    tail_uncached_messages: int = 2,
    max_total_breakpoints: int | None = None,
) -> LLMRequest:
    """Return copy of request with cache_breakpoints bounded by provider caps."""
    plan = plan_cache_breakpoints(
        request,
        provider=provider,
        cache_system=cache_system,
        cache_tools=cache_tools,
        tail_uncached_messages=tail_uncached_messages,
        max_total_breakpoints=max_total_breakpoints,
    )
    if list(plan.breakpoints) == request.cache_breakpoints:
        return request
    return request.model_copy(update={"cache_breakpoints": list(plan.breakpoints)})


__all__ = [
    "CachePlan",
    "DEFAULT_MAX_BREAKPOINTS",
    "PROVIDER_MAX_BREAKPOINTS",
    "apply_prompt_cache",
    "compute_cache_prefix_digest",
    "max_breakpoints_for_provider",
    "plan_cache_breakpoints",
]
