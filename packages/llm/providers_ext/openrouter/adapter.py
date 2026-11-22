"""OpenRouter LLM provider adapter using OpenAI-compatible HTTP transport.

Callers: ProviderRegistry, router, freemodel_gateway backup, and unit tests.
Constraints: Never logs API keys; supports optional HTTP-Referer and X-Title headers.
"""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import OpenAICompatHTTPAdapter, ProviderEndpointConfig

DEFAULT_OPENROUTER_BASE_URL: Final[str] = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL: Final[str] = "anthropic/claude-3.5-sonnet"


class OpenRouterProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for OpenRouter unified API."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_OPENROUTER_BASE_URL,
        default_model: str = DEFAULT_OPENROUTER_MODEL,
        app_referer: str | None = None,
        app_title: str | None = None,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        extra: dict[str, str] = {}
        if app_referer:
            extra["HTTP-Referer"] = app_referer
        if app_title:
            extra["X-Title"] = app_title
        super().__init__(
            ProviderEndpointConfig(
                provider_name="openrouter",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=200_000,
                supports_tools=True,
                supports_vision=True,
                supports_prompt_cache=True,
            ),
            api_key=api_key,
            extra_headers=extra,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_OPENROUTER_BASE_URL",
    "DEFAULT_OPENROUTER_MODEL",
    "OpenRouterProvider",
]
