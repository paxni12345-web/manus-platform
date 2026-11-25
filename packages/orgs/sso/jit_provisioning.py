"""Just-In-Time (JIT) user and organization membership provisioning on SSO login.

Callers: apps/api/routers/sso.py, tests/unit/orgs/sso/test_jit_provisioning.py.
Constraints: Enforces allowed email domains and deterministic group/domain role mapping.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import BaseModel, Field

from packages.contracts.common import UserId, new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role


class JitRoleRule(BaseModel):
    """Rule mapping an IdP group or email prefix/pattern to an org Role."""

    group_name: str | None = None
    email_prefix: str | None = None
    role: Role


class JitProvisioningConfig(BaseModel):
    """Per-organization JIT provisioning policy."""

    enabled: bool = True
    allowed_domains: list[str] = Field(default_factory=list)
    default_role: Role = Role.member
    role_rules: list[JitRoleRule] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ProvisionedIdentity:
    """User and organization membership created or resolved during JIT login."""

    user_id: str
    email: str
    name: str
    member: Member
    created: bool


class JitProvisioningService:
    """Provisions users and organization memberships on first SSO authentication."""

    def __init__(self) -> None:
        self._users_by_email: dict[str, tuple[str, str]] = {}
        self._members: dict[tuple[str, str], Member] = {}

    @staticmethod
    def _extract_domain(email: str) -> str:
        if "@" not in email:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid email '{email}'.")
        return email.rsplit("@", 1)[1].strip().lower()

    @staticmethod
    def resolve_role(
        *,
        email: str,
        groups: Sequence[str],
        config: JitProvisioningConfig,
    ) -> Role:
        """Evaluate JIT role mapping rules, falling back to `config.default_role`."""
        group_set = {g.strip() for g in groups if g.strip()}
        local_part = email.split("@", 1)[0].strip().lower()
        for rule in config.role_rules:
            if rule.group_name and rule.group_name in group_set:
                return rule.role
            if rule.email_prefix and local_part.startswith(rule.email_prefix.lower()):
                return rule.role
        return config.default_role

    def provision_user(
        self,
        *,
        org_id: str,
        email: str,
        name: str,
        groups: Sequence[str] = (),
        config: JitProvisioningConfig,
    ) -> ProvisionedIdentity:
        """Create or update user + org membership on SSO login via JIT rules."""
        if not config.enabled:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                "JIT provisioning is disabled for this organization.",
            )
        norm_email = email.strip().lower()
        domain = self._extract_domain(norm_email)
        allowed = {d.strip().lower() for d in config.allowed_domains}
        if allowed and domain not in allowed:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                f"Email domain '{domain}' is not permitted for JIT provisioning.",
            )

        created = False
        if norm_email in self._users_by_email:
            user_id, _ = self._users_by_email[norm_email]
            self._users_by_email[norm_email] = (user_id, name)
        else:
            user_id = new_ulid()
            self._users_by_email[norm_email] = (user_id, name)
            created = True

        role = self.resolve_role(email=norm_email, groups=groups, config=config)
        member = Member(
            org_id=org_id,
            user_id=UserId(user_id),
            role=role,
            status="active",
        )
        self._members[(org_id, user_id)] = member
        return ProvisionedIdentity(
            user_id=user_id,
            email=norm_email,
            name=name,
            member=member,
            created=created,
        )


__all__ = [
    "JitProvisioningConfig",
    "JitProvisioningService",
    "JitRoleRule",
    "ProvisionedIdentity",
]
