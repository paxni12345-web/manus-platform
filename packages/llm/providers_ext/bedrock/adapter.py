"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_BEDROCK_BASE_URL: Final[str] = (
    "https://bedrock-runtime.us-east-1.amazonaws.com/v1"
)
DEFAULT_BEDROCK_MODEL: Final[str] = "anthropic.claude-3-7-sonnet"


class BedrockProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for Amazon Bedrock."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_BEDROCK_BASE_URL,
        default_model: str = DEFAULT_BEDROCK_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="bedrock",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=200000,
                supports_tools=True,
                supports_vision=True,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_BEDROCK_BASE_URL",
    "DEFAULT_BEDROCK_MODEL",
    "BedrockProvider",
]
