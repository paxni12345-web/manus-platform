"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_VERTEX_AI_BASE_URL: Final[str] = (
    "https://us-central1-aiplatform.googleapis.com/v1beta1/openai"
)
DEFAULT_VERTEX_AI_MODEL: Final[str] = "gemini-2.5-flash"


class VertexAiProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for Google Vertex AI."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_VERTEX_AI_BASE_URL,
        default_model: str = DEFAULT_VERTEX_AI_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="vertex_ai",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=1000000,
                supports_tools=True,
                supports_vision=True,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_VERTEX_AI_BASE_URL",
    "DEFAULT_VERTEX_AI_MODEL",
    "VertexAiProvider",
]
