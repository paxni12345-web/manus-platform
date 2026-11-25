"""Unit tests for organization model and provider allowlists."""

from __future__ import annotations

import pytest

from packages.enterprise.governance import (
    ModelAllowlistEnforcer,
    ModelAllowlistPolicy,
    ModelNotAllowedError,
)


def test_blocks_unlisted_and_blocked_models() -> None:
    enforcer = ModelAllowlistEnforcer()
    enforcer.set_policy(
        ModelAllowlistPolicy(
            org_id="org-1",
            allowed_providers=frozenset({"anthropic", "openai"}),
            allowed_models=frozenset({"claude-3-7-sonnet", "gpt-4o"}),
            blocked_models=frozenset({"gpt-4o"}),
        )
    )

    enforcer.enforce("org-1", "anthropic", "claude-3-7-sonnet")
    assert enforcer.is_allowed("org-1", "anthropic", "claude-3-7-sonnet") is True

    with pytest.raises(ModelNotAllowedError, match="explicitly blocked"):
        enforcer.enforce("org-1", "openai", "gpt-4o")

    with pytest.raises(
        ModelNotAllowedError, match="provider 'google' not in allowlist"
    ):
        enforcer.enforce("org-1", "google", "gemini-2.5-pro")

    with pytest.raises(ModelNotAllowedError, match="not in allowlist"):
        enforcer.enforce("org-1", "anthropic", "claude-3-haiku")
