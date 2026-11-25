"""Unit tests for packages/orgs/sso/scim.py."""

from __future__ import annotations

from packages.orgs.sso.scim import ScimService


def test_scim_user_deactivate_revokes_sessions_and_tokens() -> None:
    revoked_calls: list[tuple[str, str]] = []
    svc = ScimService(
        on_user_deactivated=lambda org_id, user_id: revoked_calls.append(
            (org_id, user_id)
        )
    )
    user = svc.create_user("org-1", user_name="alice@acme.com", display_name="Alice")
    svc.register_session(user.id, "sess-1")
    svc.register_token(user.id, "tok-1")
    assert svc.is_session_active(user.id, "sess-1")
    assert svc.is_token_active(user.id, "tok-1")

    filtered = svc.list_users("org-1", filter_expr='userName eq "alice@acme.com"')
    assert len(filtered) == 1
    assert filtered[0].id == user.id

    deactivated = svc.deactivate_user("org-1", user.id)
    assert deactivated.active is False
    assert not svc.is_session_active(user.id, "sess-1")
    assert not svc.is_token_active(user.id, "tok-1")
    assert revoked_calls == [("org-1", user.id)]


def test_scim_groups_create_filter_and_patch() -> None:
    svc = ScimService()
    grp = svc.create_group("org-1", display_name="Engineers", members=["u-1"])
    assert len(svc.list_groups("org-1", filter_expr='displayName eq "Engineers"')) == 1

    patched = svc.patch_group(
        "org-1", grp.id, [{"op": "add", "path": "members", "value": [{"value": "u-2"}]}]
    )
    assert patched.members == ["u-1", "u-2"]
