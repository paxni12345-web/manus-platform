"""Isolated sandbox lifecycle management, ToolServer client, and providers (ADR-005).

Callers: Tools execution layer, worker runtime, API sandbox routes, and unit tests.
Constraints: Zero eager DB, Docker, or HTTP socket initialization at import time.
"""

from __future__ import annotations

from packages.sandbox.client import (
    ToolServerClient,
    ToolServerClientError,
    default_client_timeout_s,
)
from packages.sandbox.health import (
    HealthCheckResult,
    ProbeFn,
    SandboxHealthTimeoutError,
    check_sandbox_health,
    wait_until_ready,
)
from packages.sandbox.lifecycle import (
    ALLOWED_SANDBOX_TRANSITIONS,
    InvalidSandboxTransitionError,
    SandboxLifecycleRecord,
    can_transition,
    evaluate_expiration,
    should_hard_expire,
    should_idle_stop,
    transition_status,
)
from packages.sandbox.manager import SandboxLeaseStore, SandboxManager
from packages.sandbox.network_policy import (
    ProviderNetworkSpec,
    build_provider_network_spec,
    validate_network_policy,
    verify_egress_destination,
)
from packages.sandbox.pool import WarmPoolConfig, WarmPoolManager
from packages.sandbox.port_proxy import ExposedPortRecord, SandboxPortProxyManager
from packages.sandbox.providers import (
    DockerProvider,
    E2BProvider,
    FakeProvider,
    FlyProvider,
    ProviderFactory,
    SandboxProvider,
    SandboxProviderError,
    create_provider,
    get_provider,
    register_provider,
)
from packages.sandbox.quota import (
    ACTIVE_SANDBOX_STATUSES,
    SandboxQuotaConfig,
    SandboxQuotaEnforcer,
    SandboxQuotaStatus,
)
from packages.sandbox.reaper import (
    KnownIdsCallback,
    ReaperReport,
    SandboxReaper,
    SnapshotCallback,
)
from packages.sandbox.resource_limits import (
    DEFAULT_CEILINGS,
    DockerResourceFlags,
    E2BResourceFlags,
    FlyResourceFlags,
    ResourceCeilings,
    bound_exec_request,
    resolve_resource_limits,
    to_docker_flags,
    to_e2b_flags,
    to_fly_flags,
    to_provider_flags,
)
from packages.sandbox.snapshot import (
    DEFAULT_MAX_SNAPSHOT_BYTES,
    InMemorySnapshotStore,
    LocalSnapshotStore,
    SnapshotStorePort,
    WorkspaceSnapshotManager,
    WorkspaceSnapshotResult,
)
from packages.sandbox.tokens import (
    SandboxTokenClaims,
    SandboxTokenError,
    SandboxTokenManager,
    derive_sandbox_auth_secret,
    derive_sandbox_secret,
    is_sandbox_token_valid,
    mint_sandbox_token,
    verify_sandbox_token,
)

__all__ = [
    "ACTIVE_SANDBOX_STATUSES",
    "ALLOWED_SANDBOX_TRANSITIONS",
    "DEFAULT_CEILINGS",
    "DEFAULT_MAX_SNAPSHOT_BYTES",
    "DockerProvider",
    "DockerResourceFlags",
    "E2BProvider",
    "E2BResourceFlags",
    "ExposedPortRecord",
    "FakeProvider",
    "FlyProvider",
    "FlyResourceFlags",
    "HealthCheckResult",
    "InMemorySnapshotStore",
    "InvalidSandboxTransitionError",
    "KnownIdsCallback",
    "LocalSnapshotStore",
    "ProbeFn",
    "ProviderFactory",
    "ProviderNetworkSpec",
    "ReaperReport",
    "ResourceCeilings",
    "SandboxHealthTimeoutError",
    "SandboxLeaseStore",
    "SandboxLifecycleRecord",
    "SandboxManager",
    "SandboxPortProxyManager",
    "SandboxProvider",
    "SandboxProviderError",
    "SandboxQuotaConfig",
    "SandboxQuotaEnforcer",
    "SandboxQuotaStatus",
    "SandboxReaper",
    "SandboxTokenClaims",
    "SandboxTokenError",
    "SandboxTokenManager",
    "SnapshotCallback",
    "SnapshotStorePort",
    "ToolServerClient",
    "ToolServerClientError",
    "WarmPoolConfig",
    "WarmPoolManager",
    "WorkspaceSnapshotManager",
    "WorkspaceSnapshotResult",
    "bound_exec_request",
    "build_provider_network_spec",
    "can_transition",
    "check_sandbox_health",
    "create_provider",
    "default_client_timeout_s",
    "derive_sandbox_auth_secret",
    "derive_sandbox_secret",
    "evaluate_expiration",
    "get_provider",
    "is_sandbox_token_valid",
    "mint_sandbox_token",
    "register_provider",
    "resolve_resource_limits",
    "should_hard_expire",
    "should_idle_stop",
    "to_docker_flags",
    "to_e2b_flags",
    "to_fly_flags",
    "to_provider_flags",
    "transition_status",
    "validate_network_policy",
    "verify_egress_destination",
    "verify_sandbox_token",
    "wait_until_ready",
]
