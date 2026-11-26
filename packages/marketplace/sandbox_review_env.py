"""Isolated behavioral review sandbox for submitted bundles (no secrets/real data)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SandboxAction:
    """Single attempted runtime operation inside the review sandbox."""

    action_type: str  # "network_outbound", "fs_read", "env_read", "compute"
    target: str


@dataclass(frozen=True)
class SandboxReviewResult:
    """Behavioral trace and policy verdict from isolated sandbox execution."""

    allowed_actions: tuple[SandboxAction, ...]
    blocked_actions: tuple[SandboxAction, ...]
    audit_log: tuple[str, ...]
    passed: bool


@dataclass
class SandboxReviewEnv:
    """Simulates isolated bundle execution with zero secrets and strict walls."""

    allowed_workspace_prefix: str = "/sandbox/work/"
    env_vars: dict[str, str] = field(default_factory=dict)

    def run_behavioral_check(self, actions: list[SandboxAction]) -> SandboxReviewResult:
        """Evaluate actions, blocking outbound network and out-of-scope reads."""
        if self.env_vars:
            raise RuntimeError(
                "Review sandbox must not contain real secrets or env vars"
            )

        allowed: list[SandboxAction] = []
        blocked: list[SandboxAction] = []
        logs: list[str] = []

        for act in actions:
            if act.action_type == "network_outbound":
                blocked.append(act)
                logs.append(f"BLOCKED outbound network attempt to {act.target}")
            elif act.action_type == "fs_read" and not act.target.startswith(
                self.allowed_workspace_prefix
            ):
                blocked.append(act)
                logs.append(f"BLOCKED out-of-scope file read: {act.target}")
            elif act.action_type == "env_read":
                blocked.append(act)
                logs.append(f"BLOCKED environment secret read: {act.target}")
            else:
                allowed.append(act)
                logs.append(f"ALLOWED {act.action_type}: {act.target}")

        return SandboxReviewResult(
            allowed_actions=tuple(allowed),
            blocked_actions=tuple(blocked),
            audit_log=tuple(logs),
            passed=len(blocked) == 0,
        )
