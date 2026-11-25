"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_PERPLEXITY_BASE_URL: Final[str] = "https://api.perplexity.ai"
DEFAULT_PERPLEXITY_MODEL: Final[str] = "sonar-pro"


class PerplexityProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for Perplexity."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_PERPLEXITY_BASE_URL,
        default_model: str = DEFAULT_PERPLEXITY_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="perplexity",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=128000,
                supports_tools=False,
                supports_vision=False,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_PERPLEXITY_BASE_URL",
    "DEFAULT_PERPLEXITY_MODEL",
    "PerplexityProvider",
]
