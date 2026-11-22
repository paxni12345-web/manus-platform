"""Local model lifecycle manager and health checker for Ollama/vLLM.

Callers: Local provider routing, runtime startup, and unit tests.
Constraints: Imports only contracts, llm.*, httpx, and stdlib.
"""

from __future__ import annotations

from packages.llm.local.health import (
    LocalBackend,
    LocalEndpoint,
    LocalHealthStatus,
    LocalServerHealthChecker,
)
from packages.llm.local.model_manager import (
    LocalModelManager,
    LocalModelSpec,
    ModelLoadResult,
    ResourceSnapshot,
)

__all__ = [
    "LocalBackend",
    "LocalEndpoint",
    "LocalHealthStatus",
    "LocalModelManager",
    "LocalModelSpec",
    "LocalServerHealthChecker",
    "ModelLoadResult",
    "ResourceSnapshot",
]
