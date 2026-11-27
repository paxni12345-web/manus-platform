"""Authentication service: OAuth PKCE, JWT rotation, reuse detection.
Maps OAuth profiles via UserRepository and tracks token families in Redis/memory."""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from apps.api.middleware.auth import get_jwt_secret
from apps.api.services import oauth_providers as op
from packages.config.settings import Settings
from packages.contracts import api as c_api
from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.db.unit_of_work import UnitOfWork
from packages.security.jwt_tokens import JwtTokenManager

ReuseStatus = Literal["active", "reused", "missing"]


def _unauth(msg: str) -> AppError:
    return AppError(ErrorCode.AUTH_UNAUTHORIZED, msg)


@dataclass(frozen=True, slots=True)
class TokenPair:
    """Issued access and refresh JWT pair with family tracking metadata."""

    access_token: str
    refresh_token: str
    expires_in: int
    refresh_expires_in: int
    family_id: str

    def to_api_response(self) -> c_api.AuthTokenResponse:
        """Convert to public `AuthTokenResponse` (refresh stays in cookie)."""
        at, exp = self.access_token, self.expires_in
        return c_api.AuthTokenResponse(access_token=at, expires_in=exp)


@dataclass(frozen=True, slots=True)
class AuthResult:
    """Combined user profile and newly minted token pair."""

    user: c_api.UserProfileResponse
    tokens: TokenPair


class RefreshTokenStore(Protocol):
    """Persistence contract for refresh token family rotation and revocation."""

    async def register_jti(self, jti: str, uid: str, fam: str, ttl: int) -> None: ...
    async def consume_jti(self, jti: str, fam: str, ttl: int) -> ReuseStatus: ...
    async def revoke_family(self, fam: str, ttl: int) -> None: ...
    async def revoke_access_jti(self, jti: str, ttl: int) -> None: ...
    async def is_access_jti_revoked(self, jti: str) -> bool: ...


class RedisRefreshTokenStore:
    """Redis or in-memory refresh token rotation and reuse detection store."""

    def __init__(self, redis: Any = None) -> None:
        self._r = redis
        self._m: dict[str, str] | None = {} if redis is None else None

    async def _get(self, k: str) -> Any:
        return self._m.get(k) if self._m is not None else await self._r.get(k)

    async def _set(self, k: str, v: str, *, ex: int = 0, nx: bool = False) -> bool:
        if self._m is not None:
            if nx and k in self._m:
                return False
            self._m[k] = v
            return True
        return bool(await self._r.set(k, v, ex=ex, nx=nx))

    async def register_jti(self, jti: str, user_id: str, fam: str, ttl: int) -> None:
        await self._set(f"auth:rt:known:{jti}", f"{user_id}:{fam}", ex=max(60, ttl))

    async def consume_jti(self, jti: str, fam: str, ttl: int) -> ReuseStatus:
        if await self._get(f"auth:rt:revfam:{fam}"):
            return "reused"
        if (raw := await self._get(f"auth:rt:known:{jti}")) is None:
            return "reused" if await self._get(f"auth:rt:used:{jti}") else "missing"
        val = raw.decode() if isinstance(raw, bytes) else str(raw)
        if not val.endswith(f":{fam}"):
            return "missing"
        ok = await self._set(f"auth:rt:used:{jti}", fam, ex=max(60, ttl), nx=True)
        return "active" if ok else "reused"

    async def revoke_family(self, fam: str, ttl: int) -> None:
        await self._set(f"auth:rt:revfam:{fam}", "1", ex=max(60, ttl))

    async def revoke_access_jti(self, jti: str, ttl: int) -> None:
        await self._set(f"auth:at:rev:{jti}", "1", ex=max(1, ttl))

    async def is_access_jti_revoked(self, jti: str) -> bool:
        return bool(await self._get(f"auth:at:rev:{jti}"))


class InMemoryRefreshTokenStore(RedisRefreshTokenStore):
    """In-memory refresh-token family store for unit tests and dev."""

    def __init__(self) -> None:
        super().__init__(None)


def user_to_profile(u: Any) -> c_api.UserProfileResponse:
    """Map UserModel record to public UserProfileResponse DTO."""
    loc: c_api.Locale = "en" if getattr(u, "locale", "th") == "en" else "th"
    raw_ts = getattr(u, "created_at", None) or datetime.now(UTC)
    created_at = (
        raw_ts.replace(tzinfo=UTC)
        if isinstance(raw_ts, datetime) and raw_ts.tzinfo is None
        else raw_ts
    )
    d: dict[str, Any] = {
        "id": str(u.id),
        "email": str(u.email),
        "name": str(u.name),
        "locale": loc,
        "plan": str(getattr(u, "plan_id", "free")),
        "created_at": created_at,
    }
    return c_api.UserProfileResponse.model_validate(d)


class AuthService:
    """High-level authentication workflow orchestrator."""

    def __init__(
        self,
        settings: Settings,
        *,
        oauth_client: op.OAuthProviderClient | None = None,
        refresh_store: RefreshTokenStore | None = None,
        token_manager: JwtTokenManager | None = None,
        clock: Callable[[], int] | None = None,
    ) -> None:
        self._cfg, a = settings, settings.auth
        self._oauth = oauth_client or op.OAuthProviderClient(settings)
        self._store: RefreshTokenStore = refresh_store or InMemoryRefreshTokenStore()
        self._clock = clock or (lambda: int(time.time()))
        self._attl, self._rttl = a.jwt_access_ttl_seconds, a.jwt_refresh_ttl_seconds
        s = get_jwt_secret(settings) if token_manager is None else ""
        self._jwt = token_manager or JwtTokenManager(
            secret=s, access_ttl_seconds=self._attl, refresh_ttl_seconds=self._rttl
        )

    def start_oauth(
        self,
        provider: c_api.OAuthProvider,
        *,
        redirect_uri: str | None = None,
        code_challenge: str | None = None,
        state: str | None = None,
        next_path: str = "/tasks",
    ) -> dict[str, str]:
        """Build signed state + OAuth PKCE authorization URL."""
        pkce = op.create_pkce_pair() if code_challenge is None else None
        chal = code_challenge or (pkce.code_challenge if pkce else "")
        sec, ts, np, p = get_jwt_secret(self._cfg), self._clock(), next_path, provider
        st = state or op.sign_oauth_state(provider=p, secret=sec, next_path=np, now=ts)
        build = self._oauth.build_authorization_url
        url = build(p, state=st, code_challenge=chal, redirect_uri=redirect_uri)
        extra = {"code_verifier": pkce.code_verifier} if pkce else {}
        return {"authorization_url": url, "state": st, **extra}

    async def handle_oauth_callback(
        self,
        uow: UnitOfWork,
        *,
        provider: c_api.OAuthProvider,
        payload: c_api.OAuthCallbackRequest,
        expected_state: str | None = None,
        redirect_uri: str | None = None,
        ip: str | None = None,
    ) -> AuthResult:
        """Verify state, exchange OAuth code, upsert user, and issue JWTs."""
        s, ts, p, rd = get_jwt_secret(self._cfg), self._clock(), payload, redirect_uri
        es, pv, v = expected_state, provider, op.verify_oauth_state
        v(p.state, expected_provider=pv, secret=s, expected_state=es, now=ts)
        ex, cv = self._oauth.exchange_code, p.code_verifier
        info = await ex(provider=pv, code=p.code, code_verifier=cv, redirect_uri=rd)
        loc: c_api.Locale = "en" if self._cfg.default_locale == "en" else "th"
        up = uow.users.upsert_from_oauth
        sub, em, nm = info.subject, str(info.email), info.name
        u = await up(provider=pv, subject=sub, email=em, name=nm, locale=loc)
        if not u.is_active:
            raise AppError(ErrorCode.AUTH_FORBIDDEN, "User account is disabled.")
        toks = await self.issue_tokens_for_user(u)
        await _audit(uow, u.id, "auth.oauth_login", u.id, ip, provider=pv)
        return AuthResult(user=user_to_profile(u), tokens=toks)

    async def issue_tokens_for_user(
        self, user: Any, *, family_id: str | None = None
    ) -> TokenPair:
        """Mint access & refresh JWTs and persist active refresh JTI."""
        now, fam, mgr = self._clock(), family_id or new_ulid(), self._jwt
        ex = {"email": user.email, "role": user.role}
        at = mgr.create_access_token(user.id, extra_claims=ex, now=now)
        rt = mgr.create_refresh_token(user.id, extra_claims={"fam": fam}, now=now)
        rc = mgr.verify_token(rt, expected_type="refresh", now=now)
        await self._store.register_jti(rc.jti, user.id, fam, self._rttl)
        return TokenPair(at, rt, self._attl, self._rttl, fam)

    async def refresh_session(
        self, uow: UnitOfWork, *, refresh_token: str, ip: str | None = None
    ) -> AuthResult:
        """Rotate refresh token atomically; revoke family on reuse."""
        if not refresh_token.strip():
            raise _unauth("Refresh token is required.")
        now, rt, ttl = self._clock(), refresh_token, self._rttl
        c = self._jwt.verify_token(rt, expected_type="refresh", now=now)
        if not (fam := str(c.extra.get("fam") or "")):
            raise _unauth("Refresh token missing family.")
        status = await self._store.consume_jti(c.jti, fam, ttl)
        if status == "reused":
            await self._store.revoke_family(fam, ttl)
            await _audit(uow, c.sub, "auth.refresh_reuse", fam, ip)
            raise _unauth("Refresh token reuse detected.")
        if status != "active":
            raise _unauth("Refresh token invalid.")
        if (u := await uow.users.get(c.sub)) is None or not u.is_active:
            await self._store.revoke_family(fam, ttl)
            raise _unauth("User not found or inactive.")
        toks = await self.issue_tokens_for_user(u, family_id=fam)
        return AuthResult(user=user_to_profile(u), tokens=toks)

    async def logout(
        self,
        uow: UnitOfWork,
        *,
        refresh_token: str | None = None,
        access_token: str | None = None,
        actor_user_id: str | None = None,
        ip: str | None = None,
    ) -> None:
        """Revoke token family and/or access JTI upon user logout."""
        now, v = self._clock(), self._jwt.verify_token
        actor = actor_user_id or "anonymous"
        for is_rt, raw in ((True, refresh_token), (False, access_token)):
            if raw:
                with suppress(AppError):
                    c = v(raw, expected_type="refresh" if is_rt else "access", now=now)
                    actor = c.sub
                    if is_rt and (fam := str(c.extra.get("fam") or "")):
                        await self._store.revoke_family(fam, self._rttl)
                    elif not is_rt:
                        await self._store.revoke_access_jti(c.jti, max(1, c.exp - now))
        await _audit(uow, actor, "auth.logout", actor, ip)


async def _audit(uow: Any, a: str, act: str, t: str, ip: str | None, **kw: Any) -> None:
    if (aud := getattr(uow, "audit", None)) is not None and hasattr(aud, "record"):
        await aud.record(a, act, t, kw, ip)
