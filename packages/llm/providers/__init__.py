"""Built-in LLMProvider implementations and test/replay adapters.

Callers: ProviderRegistry, LLM client, evals runner, and unit tests.
Constraints: Providers import vendor SDKs lazily inside constructors/factories.
"""

from __future__ import annotations

from packages.llm.providers.anthropic import AnthropicProvider
from packages.llm.providers.gemini import GeminiProvider
from packages.llm.providers.mock import (
    MockMatcher,
    MockProvider,
    MockScriptExhaustedError,
)
from packages.llm.providers.openai_compat import OpenAICompatProvider
from packages.llm.providers.replay import (
    CassetteMismatchError,
    ReplayProvider,
    canonical_request_hash,
)

__all__ = [
    "AnthropicProvider",
    "CassetteMismatchError",
    "GeminiProvider",
    "MockMatcher",
    "MockProvider",
    "MockScriptExhaustedError",
    "OpenAICompatProvider",
    "ReplayProvider",
    "canonical_request_hash",
]
