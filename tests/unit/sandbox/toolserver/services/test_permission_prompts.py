"""Unit tests for packages/sandbox/toolserver/services/permission_prompts.py."""

from __future__ import annotations

from packages.sandbox.toolserver.services.permission_prompts import (
    PermissionPromptPolicy,
)


def test_permission_prompts_deny_sensitive_by_default() -> None:
    """Denies geolocation, camera, microphone, and notifications by default."""
    pol = PermissionPromptPolicy()
    for perm in ("geolocation", "camera", "microphone", "notifications"):
        assert pol.handle_request(perm) is False
    assert len(pol.audit_log) == 4
