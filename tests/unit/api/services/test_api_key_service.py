"""Unit tests for ApiKeyService creation, verification, scope checks, and IDOR."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pytest

from apps.api.services.api_key_service import ApiKeyService
from packages.config.settings import Settings
from packages.contracts.api import CreateApiKeyRequest
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.security.audit import InMemoryAuditSink


@dataclass
class FakeUser:
    """Minimal user stub for API key service tests."""

    id: str
    email: str
    name: str = "User"
    role: str = "member"
    is_active: bool = True
    plan_id: str = "free"
    locale: str = "th"
    created_at: datetime = field(default_factory=utc_now)


@dataclass
class FakeApiKey:
    """Minimal API key DB stub for unit tests."""

    id: str
    user_id: str
    name: str
    prefix: str
    key_hash: str
    scopes: list[str]
    created_at: datetime = field(default_factory=utc_now)
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None


class FakeUserRepo:
    def __init__(self, users: list[FakeUser]) -> None:
        self._users = {u.id: u for u in users}

    async def get(self, user_id: str) -> FakeUser | None:
        return self._users.get(user_id)


class FakeApiKeyRepo:
    def __init__(self) -> None:
        self._rows: dict[str, FakeApiKey] = {}
        self._seq = 0

    async def get(self, key_id: str) -> FakeApiKey | None:
        return self._rows.get(key_id)

    async def create(
        self,
        *,
        user_id: str,
        prefix: str,
        key_hash: str,
        name: str = "default",
        scopes: tuple[str, ...] | list[str] = (),
        key_id: str | None = None,
    ) -> FakeApiKey:
        self._seq += 1
        kid = key_id or f"key_{self._seq:022d}"
        rec = FakeApiKey(
            id=kid,
            user_id=user_id,
            name=name,
            prefix=prefix,
            key_hash=key_hash,
            scopes=list(scopes),
        )
        self._rows[kid] = rec
        return rec

    async def find_by_prefix(
        self, prefix: str, include_revoked: bool = False
    ) -> FakeApiKey | None:
        for rec in self._rows.values():
            if rec.prefix == prefix and (include_revoked or rec.revoked_at is None):
                return rec
        return None

    async def list_by_user(
        self, user_id: str, include_revoked: bool = False
    ) -> list[FakeApiKey]:
        return [
            r
            for r in self._rows.values()
            if r.user_id == user_id and (include_revoked or r.revoked_at is None)
        ]

    async def revoke(self, key_id: str, user_id: str | None = None) -> bool:
        rec = self._rows.get(key_id)
        if rec is None or (user_id is not None and rec.user_id != user_id):
            return False
        rec.revoked_at = utc_now()
        return True

    async def touch(self, key_id: str) -> bool:
        if rec := self._rows.get(key_id):
            rec.last_used_at = utc_now()
            return True
        return False


class FakeUoW:
    def __init__(self, users: list[FakeUser]) -> None:
        self.users = FakeUserRepo(users)
        self.api_keys = FakeApiKeyRepo()
        self.audit = InMemoryAuditSink()


@pytest.mark.asyncio
async def test_create_list_verify_and_revoke_blocks_reuse(
    test_settings: Settings,
) -> None:
    svc = ApiKeyService(test_settings)
    uow: Any = FakeUoW([FakeUser(id="usr_alice", email="alice@example.com")])

    created = await svc.create_key(
        uow,
        user_id="usr_alice",
        payload=CreateApiKeyRequest(name="CI Key", scopes=["tasks:read"]),
    )
    assert created.secret.startswith(f"{created.api_key.prefix}.")
    assert "secret" not in created.api_key.model_dump()

    listed = await svc.list_keys(uow, user_id="usr_alice")
    assert len(listed) == 1
    assert listed[0].id == created.api_key.id

    principal = await svc.verify_and_resolve(
        uow, raw_key=created.secret, required_scopes=("tasks:read",)
    )
    assert principal.user_id == "usr_alice"
    assert (await uow.api_keys.get(created.api_key.id)).last_used_at is not None

    with pytest.raises(AppError) as scope_err:
        await svc.verify_and_resolve(
            uow, raw_key=created.secret, required_scopes=("tasks:write",)
        )
    assert scope_err.value.code == ErrorCode.AUTH_FORBIDDEN

    res = await svc.revoke_key(uow, user_id="usr_alice", api_key_id=created.api_key.id)
    assert res.ok is True

    with pytest.raises(AppError) as rev_err:
        await svc.verify_and_resolve(uow, raw_key=created.secret)
    assert rev_err.value.code == ErrorCode.AUTH_UNAUTHORIZED


@pytest.mark.asyncio
async def test_idor_revoke_and_non_admin_scope_escalation_blocked(
    test_settings: Settings,
) -> None:
    svc = ApiKeyService(test_settings)
    uow: Any = FakeUoW(
        [
            FakeUser(id="usr_alice", email="alice@example.com"),
            FakeUser(id="usr_bob", email="bob@example.com"),
        ]
    )
    with pytest.raises(AppError) as esc_err:
        await svc.create_key(
            uow,
            user_id="usr_alice",
            user_role="member",
            payload=CreateApiKeyRequest(name="Escalate", scopes=["*"]),
        )
    assert esc_err.value.code == ErrorCode.AUTH_FORBIDDEN

    created = await svc.create_key(
        uow,
        user_id="usr_alice",
        payload=CreateApiKeyRequest(name="Alice Key", scopes=["tasks:read"]),
    )
    with pytest.raises(AppError) as idor_err:
        await svc.revoke_key(uow, user_id="usr_bob", api_key_id=created.api_key.id)
    assert idor_err.value.http_status == 404
    principal = await svc.verify_and_resolve(uow, raw_key=created.secret)
    assert principal.user_id == "usr_alice"
