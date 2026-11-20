"""Sandbox tool-server runtime package isolated inside execution containers (ADR-003).

Callers: Toolserver FastAPI app, sandbox image entrypoint, and unit tests.
Constraints: Never imports packages.db or packages.config.secrets.
"""

from __future__ import annotations

from packages.contracts.sandbox import ExecRequest, ExecResult, ResourceLimits

TOOLSERVER_API_VERSION = "1.0.0"

__all__ = [
    "TOOLSERVER_API_VERSION",
    "ExecRequest",
    "ExecResult",
    "ResourceLimits",
]
