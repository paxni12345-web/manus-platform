"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_MOONSHOT_BASE_URL: Final[str] = "https://api.moonshot.cn/v1"
DEFAULT_MOONSHOT_MODEL: Final[str] = "moonshot-v1-128k"


class MoonshotProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for Moonshot."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_MOONSHOT_BASE_URL,
        default_model: str = DEFAULT_MOONSHOT_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="moonshot",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=128000,
                supports_tools=True,
                supports_vision=False,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_MOONSHOT_BASE_URL",
    "DEFAULT_MOONSHOT_MODEL",
    "MoonshotProvider",
]
