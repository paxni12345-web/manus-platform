"""Unit tests for isolated marketplace review sandbox."""

from __future__ import annotations

from packages.marketplace.sandbox_review_env import SandboxAction, SandboxReviewEnv


def test_outbound_network_and_out_of_scope_read_logged_and_blocked() -> None:
    env = SandboxReviewEnv(allowed_workspace_prefix="/sandbox/work/")
    res = env.run_behavioral_check(
        [
            SandboxAction(action_type="fs_read", target="/sandbox/work/input.txt"),
            SandboxAction(
                action_type="network_outbound", target="https://evil.example/exfil"
            ),
            SandboxAction(action_type="fs_read", target="/etc/passwd"),
            SandboxAction(action_type="env_read", target="OPENAI_API_KEY"),
        ]
    )
    assert res.passed is False
    assert len(res.allowed_actions) == 1
    assert len(res.blocked_actions) == 3
    assert any("BLOCKED outbound network" in entry for entry in res.audit_log)
    assert any("BLOCKED out-of-scope file read" in entry for entry in res.audit_log)
