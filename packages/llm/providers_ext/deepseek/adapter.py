"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_DEEPSEEK_BASE_URL: Final[str] = "https://api.deepseek.com/v1"
DEFAULT_DEEPSEEK_MODEL: Final[str] = "deepseek-chat"


class DeepseekProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for DeepSeek."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_DEEPSEEK_BASE_URL,
        default_model: str = DEFAULT_DEEPSEEK_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="deepseek",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=65536,
                supports_tools=True,
                supports_vision=False,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_DEEPSEEK_BASE_URL",
    "DEFAULT_DEEPSEEK_MODEL",
    "DeepseekProvider",
]
