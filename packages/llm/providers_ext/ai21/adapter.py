"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_AI21_BASE_URL: Final[str] = "https://api.ai21.com/studio/v1"
DEFAULT_AI21_MODEL: Final[str] = "jamba-large-1.6"


class Ai21Provider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for AI21."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_AI21_BASE_URL,
        default_model: str = DEFAULT_AI21_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="ai21",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=256000,
                supports_tools=True,
                supports_vision=False,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_AI21_BASE_URL",
    "DEFAULT_AI21_MODEL",
    "Ai21Provider",
]
