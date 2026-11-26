"""Unit tests for per-org/user GUI app allowlist enforcement."""

from __future__ import annotations

from packages.gui_agent.safety.app_allowlist import AllowlistPolicy, AppAllowlist


def test_app_outside_allowlist_is_blocked() -> None:
    allowlist = AppAllowlist(
        default_policy=AllowlistPolicy(
            allowed_apps=("firefox", "libreoffice*"),
            allowed_domains=("*.example.com", "docs.python.org"),
        )
    )
    allowed = allowlist.check("firefox", domain="app.example.com")
    assert allowed.allowed is True

    blocked_app = allowlist.check("terminal")
    assert blocked_app.allowed is False
    assert "not in allowed_apps" in blocked_app.reason

    blocked_domain = allowlist.check("firefox", domain="evil.org")
    assert blocked_domain.allowed is False
    assert "not in allowed_domains" in blocked_domain.reason


def test_user_and_org_policy_overrides_and_denylist() -> None:
    allowlist = AppAllowlist(
        default_policy=AllowlistPolicy(allowed_apps=("calculator",))
    )
    allowlist.set_org_policy(
        "org-1",
        AllowlistPolicy(
            allowed_apps=("chromium", "calculator"),
            denied_apps=("chromium",),
        ),
    )
    allowlist.set_user_policy(
        "org-1",
        "user-1",
        AllowlistPolicy(allowed_apps=("evince",)),
    )

    org_decision = allowlist.check("chromium", org_id="org-1")
    assert org_decision.allowed is False
    assert org_decision.matched_rule == "denied_apps:chromium"

    user_decision = allowlist.check("evince", org_id="org-1", user_id="user-1")
    assert user_decision.allowed is True
