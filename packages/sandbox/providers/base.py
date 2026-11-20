"""Pluggable SandboxProvider protocol definition (ADR-005).

Callers: Sandbox manager, Docker/E2B/Fly/Fake providers, and unit tests.
Constraints: Depends solely on packages/contracts/sandbox.py; zero upward imports.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from packages.contracts.sandbox import ExecRequest, ExecResult, SandboxInfo, SandboxSpec


class SandboxProviderError(RuntimeError):
    """Raised when a sandbox provider fails to provision or control a sandbox."""


@runtime_checkable
class SandboxProvider(Protocol):
    """Lifecycle and command execution contract for pluggable sandbox backends."""

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Provision a new isolated sandbox for task_id according to spec."""
        ...

    async def start(self, sandbox_id: str) -> SandboxInfo:
        """Start an existing stopped or created sandbox and return updated metadata."""
        ...

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        """Stop a running sandbox while preserving its workspace state."""
        ...

    async def delete(self, sandbox_id: str) -> None:
        """Permanently terminate and clean up the sandbox and its resources."""
        ...

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        """Execute a raw command inside the sandbox and return execution output."""
        ...

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        """Return the internal tool-server base URL if ready, else None."""
        ...

    async def list(self) -> list[SandboxInfo]:
        """List all known sandboxes currently managed by this provider."""
        ...


__all__ = ["SandboxProvider", "SandboxProviderError"]
