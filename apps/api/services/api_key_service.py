"""API key lifecycle service: creation, one-time secret, verification, revoke.

Delegates digest minting/HMAC verification to `packages.security.api_key_hashing`,
enforces owner-only IDOR guards, and blocks revoked or under-scoped keys.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, Final

from pydantic import SecretStr

from apps.api.middleware.auth import AuthPrincipal, enforce_scopes, get_api_key_pepper
from packages.config.settings import Settings
from packages.contracts.api import (
    ApiKeySummary,
    CreateApiKeyRequest,
    CreateApiKeyResponse,
    OkResponse,
)
from packages.contracts.common import ApiKeyId
from packages.contracts.errors import AppError, ErrorCode
from packages.db.unit_of_work import UnitOfWork
from packages.security.api_key_hashing import (
    extract_api_key_prefix,
    generate_api_key,
    verify_api_key,
)

_SCOPE_RE: Final = re.compile(r"^(?:\*|[a-z][a-z0-9_:-]{1,48}(?::\*)?)$")
_PRIVILEGED_SCOPES: Final = frozenset({"*", "admin", "admin:*"})


def api_key_to_summary(record: Any) -> ApiKeySummary:
    """Convert `ApiKeyModel` into public summary without hashes or secrets."""
    return ApiKeySummary(
        id=ApiKeyId(str(record.id)),
        name=str(record.name),
        prefix=str(record.prefix),
        scopes=[str(s) for s in (record.scopes or ())],
        created_at=record.created_at,
        last_used_at=getattr(record, "last_used_at", None),
        revoked_at=getattr(record, "revoked_at", None),
    )


def normalize_scopes(scopes: Sequence[str], *, user_role: str) -> list[str]:
    """Validate, deduplicate, and enforce non-escalation on requested scopes."""
    seen: list[str] = []
    for raw in scopes:
        cleaned = raw.strip()
        if not cleaned or not _SCOPE_RE.fullmatch(cleaned):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Invalid API key scope: '{raw}'."
            )
        if user_role != "admin" and (
            cleaned in _PRIVILEGED_SCOPES or cleaned.startswith("admin:")
        ):
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                f"Scope '{cleaned}' requires admin privileges.",
            )
        if cleaned not in seen:
            seen.append(cleaned)
    return seen


class ApiKeyService:
    """Service managing user-owned API keys and constant-time verification."""

    def __init__(
        self, settings: Settings, *, pepper: str | SecretStr | None = None
    ) -> None:
        self._settings = settings
        self._pepper = pepper or get_api_key_pepper(settings)

    async def create_key(
        self,
        uow: UnitOfWork,
        *,
        user_id: str,
        user_role: str = "member",
        payload: CreateApiKeyRequest,
        ip: str | None = None,
    ) -> CreateApiKeyResponse:
        """Mint API key, save prefix + HMAC digest, and return secret once."""
        clean_name = payload.name.strip()
        if not clean_name:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "API key name must not be blank."
            )
        clean_scopes = normalize_scopes(payload.scopes, user_role=user_role)
        generated = generate_api_key(pepper=self._pepper)
        record = await uow.api_keys.create(
            user_id=user_id,
            prefix=generated.prefix,
            key_hash=generated.key_hash,
            name=clean_name,
            scopes=clean_scopes,
        )
        await self._safe_audit(
            uow,
            actor=user_id,
            action="api_key.create",
            target=record.id,
            meta={"prefix": record.prefix, "scopes": clean_scopes},
            ip=ip,
        )
        return CreateApiKeyResponse(
            api_key=api_key_to_summary(record),
            secret=generated.raw_key.get_secret_value(),
        )

    async def list_keys(
        self,
        uow: UnitOfWork,
        *,
        user_id: str,
        include_revoked: bool = False,
    ) -> list[ApiKeySummary]:
        """List non-secret API key summaries owned by `user_id`."""
        records = await uow.api_keys.list_by_user(
            user_id, include_revoked=include_revoked
        )
        return [api_key_to_summary(rec) for rec in records]

    async def revoke_key(
        self,
        uow: UnitOfWork,
        *,
        user_id: str,
        api_key_id: str,
        ip: str | None = None,
    ) -> OkResponse:
        """Revoke key strictly owned by `user_id`; return 404 on IDOR mismatch."""
        record = await uow.api_keys.get(api_key_id)
        if record is None or record.user_id != user_id:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK, "API key not found.", http_status=404
            )
        await uow.api_keys.revoke(api_key_id, user_id=user_id)
        await self._safe_audit(
            uow,
            actor=user_id,
            action="api_key.revoke",
            target=api_key_id,
            meta={"prefix": record.prefix},
            ip=ip,
        )
        return OkResponse(ok=True)

    async def verify_and_resolve(
        self,
        uow: UnitOfWork,
        *,
        raw_key: str,
        required_scopes: Sequence[str] = (),
    ) -> AuthPrincipal:
        """Verify raw API key, reject revoked keys, and enforce required scopes."""
        prefix = extract_api_key_prefix(raw_key)
        record = await uow.api_keys.find_by_prefix(prefix, include_revoked=True)
        if record is None or record.revoked_at is not None:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "API key is invalid or revoked."
            )
        if not verify_api_key(raw_key, record.key_hash, pepper=self._pepper):
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid API key secret.")
        user = await uow.users.get(record.user_id)
        if user is None or not user.is_active:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "API key owner is inactive.")
        await uow.api_keys.touch(record.id)
        principal = AuthPrincipal(
            user_id=user.id,
            email=user.email,
            role=user.role,
            scopes=tuple(str(s) for s in (record.scopes or ())),
            auth_method="api_key",
            api_key_id=rec_id(record),
        )
        if required_scopes:
            enforce_scopes(principal, required_scopes)
        return principal

    async def _safe_audit(
        self,
        uow: UnitOfWork,
        *,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None,
    ) -> None:
        audit = getattr(uow, "audit", None)
        if audit is not None and hasattr(audit, "record"):
            await audit.record(actor, action, target, meta, ip)


def rec_id(record: Any) -> str:
    """Extract normalized string id from key model."""
    return str(record.id)
