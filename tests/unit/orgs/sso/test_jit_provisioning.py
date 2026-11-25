"""Unit tests for packages/orgs/sso/jit_provisioning.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role
from packages.orgs.sso.jit_provisioning import (
    JitProvisioningConfig,
    JitProvisioningService,
    JitRoleRule,
)


def test_jit_provisions_new_user_with_rule_mapped_role() -> None:
    svc = JitProvisioningService()
    cfg = JitProvisioningConfig(
        allowed_domains=["acme.com"],
        default_role=Role.member,
        role_rules=[
            JitRoleRule(group_name="it-admins", role=Role.admin),
            JitRoleRule(group_name="auditors", role=Role.viewer),
        ],
    )

    admin_res = svc.provision_user(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        email="alice@acme.com",
        name="Alice",
        groups=["engineering", "it-admins"],
        config=cfg,
    )
    assert admin_res.created is True
    assert admin_res.member.role == Role.admin

    member_res = svc.provision_user(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        email="bob@acme.com",
        name="Bob",
        groups=["engineering"],
        config=cfg,
    )
    assert member_res.created is True
    assert member_res.member.role == Role.member


def test_jit_rejects_disallowed_domain() -> None:
    svc = JitProvisioningService()
    cfg = JitProvisioningConfig(allowed_domains=["acme.com"])
    with pytest.raises(AppError) as exc:
        svc.provision_user(
            org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            email="eve@gmail.com",
            name="Eve",
            config=cfg,
        )
    assert exc.value.code == ErrorCode.ORG_PERMISSION_DENIED
