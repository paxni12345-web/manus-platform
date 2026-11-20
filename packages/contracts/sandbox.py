"""Sandbox specification, resource limits, network policy, and command execution DTOs.

Callers: Sandbox providers/manager, toolserver schemas, and security egress policies.
Constraints: ResourceLimits must be > 0; deny_cidrs defaults block internal nets.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final, Literal

from pydantic import BaseModel, Field

from packages.contracts.common import SandboxId, TaskId, UtcDateTime

DEFAULT_DENY_CIDRS: Final[tuple[str, ...]] = (
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "169.254.0.0/16",
    "127.0.0.0/8",
    "::1/128",
    "fc00::/7",
    "fe80::/10",
)


class SandboxStatus(StrEnum):
    """Lifecycle states for an isolated task sandbox."""

    creating = "creating"
    ready = "ready"
    busy = "busy"
    idle = "idle"
    stopped = "stopped"
    deleted = "deleted"


class ResourceLimits(BaseModel):
    """Strict positive compute and runtime limits for a sandbox container."""

    cpu_cores: float = Field(default=1.0, gt=0.0)
    memory_mb: int = Field(default=1024, gt=0)
    disk_mb: int = Field(default=4096, gt=0)
    pids_limit: int = Field(default=128, gt=0)
    cmd_timeout_s: int = Field(default=120, gt=0)


class NetworkPolicy(BaseModel):
    """Sandbox egress network policy blocking RFC1918, loopback, and metadata IPs."""

    mode: Literal["restricted_public", "none"] = "restricted_public"
    allow_domains: list[str] = Field(default_factory=list)
    deny_cidrs: list[str] = Field(default_factory=lambda: list(DEFAULT_DENY_CIDRS))


class SandboxSpec(BaseModel):
    """Desired configuration used by a SandboxProvider to provision a sandbox."""

    image: str = Field(min_length=1)
    limits: ResourceLimits = Field(default_factory=ResourceLimits)
    network: NetworkPolicy = Field(default_factory=NetworkPolicy)
    env: dict[str, str] = Field(default_factory=dict)


class SandboxInfo(BaseModel):
    """Runtime metadata describing a provisioned sandbox instance."""

    id: SandboxId
    task_id: TaskId
    provider: str = Field(min_length=1)
    external_id: str = Field(min_length=1)
    status: SandboxStatus
    endpoint: str | None = None
    created_at: UtcDateTime
    expires_at: UtcDateTime | None = None


class ExecRequest(BaseModel):
    """Command execution request sent to the sandbox tool server."""

    command: str = Field(min_length=1)
    cwd: str = "/workspace"
    timeout_s: int = Field(default=60, gt=0, le=600)
    env: dict[str, str] = Field(default_factory=dict)
    background: bool = False
    session_id: str | None = None


class ExecResult(BaseModel):
    """Result returned by the sandbox tool server after executing a command."""

    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    duration_ms: int = Field(default=0, ge=0)
    session_id: str | None = None


__all__ = [
    "DEFAULT_DENY_CIDRS",
    "ExecRequest",
    "ExecResult",
    "NetworkPolicy",
    "ResourceLimits",
    "SandboxInfo",
    "SandboxSpec",
    "SandboxStatus",
]
