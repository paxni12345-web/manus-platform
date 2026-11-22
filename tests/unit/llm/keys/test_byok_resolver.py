"""Unit tests for BYOKResolver org isolation."""

from __future__ import annotations

import pytest

from packages.llm.errors import LLMAuthError
from packages.llm.keys.byok_resolver import BYOKResolver, OrgKeyPolicy
from packages.llm.keys.key_pool import KeyPool


def test_byok_never_uses_other_orgs_key() -> None:
    pool = KeyPool()
    pool.register("groq", "plat-1", "gsk-platform")

    resolver = BYOKResolver(platform_pool=pool)
    resolver.register_org_key("org-a", "groq", "org-a-key", "gsk-org-a")
    resolver.register_user_key("org-a", "user-1", "groq", "u1-key", "gsk-u1")

    # User in org-a gets user key
    r_user = resolver.resolve(org_id="org-a", user_id="user-1", provider="groq")
    assert r_user.source == "byok_user"
    assert r_user.slot.get_plaintext() == "gsk-u1"

    # Another user in org-a gets org-a key
    r_org = resolver.resolve(org_id="org-a", user_id="user-2", provider="groq")
    assert r_org.source == "byok_org"
    assert r_org.slot.get_plaintext() == "gsk-org-a"

    # org-b with require_byok=True cannot use org-a or platform key
    with pytest.raises(LLMAuthError):
        resolver.resolve(
            org_id="org-b",
            provider="groq",
            policy=OrgKeyPolicy(org_id="org-b", require_byok=True),
        )

    # org-b with platform fallback allowed gets platform key, never org-a's key
    r_plat = resolver.resolve(org_id="org-b", provider="groq")
    assert r_plat.source == "platform"
    assert r_plat.slot.get_plaintext() == "gsk-platform"
