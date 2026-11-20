"""Authentication middleware and FastAPI dependencies for JWT and API keys.

Decodes Bearer JWTs, session cookies, and X-API-Key headers into AuthPrincipal,
enforcing required scopes and restricting dev bypass to non-prod environments.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Annotated, Any, Final, Literal

from fastapi import Depends, Request

from apps.api.deps import DEV_USER_EMAIL, DEV_USER_ID, get_app_settings, get_uow
from apps.api.middleware.error_handler import app_error_to_payload
from packages.config.settings import Settings
from packages.contracts.errors import AppError, ErrorCode
from packages.db.unit_of_work import UnitOfWork
from packages.security.api_key_hashing import extract_api_key_prefix, verify_api_key
from packages.security.jwt_tokens import JwtTokenManager

ASGIApp = Callable[..., Awaitable[Any]]
ACCESS_COOKIE_NAMES: Final = ("manus_access_token", "access_token", "manus_session")
_DEV_ENVS: Final = frozenset({"local", "dev", "development", "test"})


@dataclass(frozen=True, slots=True)
class AuthPrincipal:
    """Resolved identity and granted scopes for an authenticated request."""

    user_id: str
    email: str
    role: str = "member"
    scopes: tuple[str, ...] = ()
    auth_method: Literal["jwt", "api_key", "dev_bypass"] = "jwt"
    token_jti: str | None = None
    api_key_id: str | None = None
    token_exp: int | None = None

    def has_scope(self, required: str) -> bool:
        """Return True if principal holds `required` via role/wildcard/match."""
        if self.role == "admin" or "*" in self.scopes or required in self.scopes:
            return True
        return ":" in required and f"{required.split(':', 1)[0]}:*" in self.scopes

    def missing_scopes(self, required: Iterable[str]) -> list[str]:
        """Return required scopes absent from this principal."""
        return [s for s in required if not self.has_scope(s)]


AuthContext = AuthPrincipal
_DEV: Final = AuthPrincipal(DEV_USER_ID, DEV_USER_EMAIL, "admin", ("*",), "dev_bypass")


def get_jwt_secret(settings: Settings) -> str:
    """Return configured JWT secret or raise 500 INTERNAL_ERROR if absent."""
    sec = settings.auth.jwt_secret
    if sec is None or not (raw := sec.get_secret_value()):
        raise AppError(ErrorCode.INTERNAL_ERROR, "JWT secret is not configured.")
    return raw


def get_api_key_pepper(settings: Settings) -> str:
    """Resolve HMAC pepper used for API key digest generation and checks."""
    if (cfg := getattr(settings.auth, "api_key_pepper", None)) is not None:
        raw = cfg.get_secret_value() if hasattr(cfg, "get_secret_value") else str(cfg)
        if len(raw) >= 16:
            return raw
    return get_jwt_secret(settings)


def is_dev_auth_bypass_allowed(settings: Settings) -> bool:
    """Allow dev single-user bypass strictly outside staging/production."""
    env = settings.app_env.lower()
    return settings.auth.dev_single_user_bypass and env in _DEV_ENVS


def extract_credentials(
    headers: Mapping[str, str], cookies: Mapping[str, str]
) -> tuple[Literal["jwt", "api_key"], str] | None:
    """Extract API key or JWT credential from headers or httpOnly cookies."""
    low = {k.lower(): v for k, v in headers.items()}
    if api_key := low.get("x-api-key", "").strip():
        return ("api_key", api_key)
    if auth_hdr := low.get("authorization", "").strip():
        parts = auth_hdr.split(None, 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid Authorization scheme.")
        tok = parts[1].strip()
        return ("api_key" if tok.count(".") == 1 else "jwt", tok)
    for name in ACCESS_COOKIE_NAMES:
        if val := cookies.get(name, "").strip():
            return ("jwt", val)
    return None


async def authenticate_jwt_token(
    token: str,
    *,
    settings: Settings,
    now: int | None = None,
    revocation_check: Callable[[str], Awaitable[bool]] | None = None,
) -> AuthPrincipal:
    """Verify access JWT signature, expiry, and optional JTI revocation."""
    a = settings.auth
    mgr = JwtTokenManager(
        secret=get_jwt_secret(settings),
        access_ttl_seconds=a.jwt_access_ttl_seconds,
        refresh_ttl_seconds=a.jwt_refresh_ttl_seconds,
    )
    claims = mgr.verify_token(token, expected_type="access", now=now)
    if revocation_check is not None and await revocation_check(claims.jti):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Access token revoked.")
    raw = claims.extra.get("scopes", ())
    scopes = tuple(str(s) for s in raw) if isinstance(raw, (list, tuple)) else ()
    role = str(claims.extra.get("role", "member"))
    email = str(claims.extra.get("email", ""))
    jti, exp = claims.jti, claims.exp
    return AuthPrincipal(claims.sub, email, role, scopes, "jwt", jti, None, exp)


async def authenticate_api_key_token(
    raw_key: str, *, settings: Settings, uow: UnitOfWork
) -> AuthPrincipal:
    """Verify API key prefix lookup + peppered HMAC and check owner status."""
    prefix = extract_api_key_prefix(raw_key)
    rec = await uow.api_keys.find_by_prefix(prefix, include_revoked=True)
    if rec is None or rec.revoked_at is not None:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid or revoked API key.")
    if not verify_api_key(raw_key, rec.key_hash, pepper=get_api_key_pepper(settings)):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid API key secret.")
    u = await uow.users.get(rec.user_id)
    if u is None or not u.is_active:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "API key owner inactive.")
    await uow.api_keys.touch(rec.id)
    scopes = tuple(str(s) for s in (rec.scopes or ()))
    return AuthPrincipal(u.id, u.email, u.role, scopes, "api_key", None, rec.id)


async def authenticate_credentials(
    *,
    headers: Mapping[str, str],
    cookies: Mapping[str, str],
    settings: Settings,
    uow: UnitOfWork | None = None,
    now: int | None = None,
    revocation_check: Callable[[str], Awaitable[bool]] | None = None,
) -> AuthPrincipal:
    """Authenticate headers/cookies or allow explicit non-prod dev bypass."""
    creds = extract_credentials(headers, cookies)
    if creds is None:
        if is_dev_auth_bypass_allowed(settings):
            return _DEV
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Authentication required.")
    if creds[0] == "jwt":
        return await authenticate_jwt_token(
            creds[1], settings=settings, now=now, revocation_check=revocation_check
        )
    if uow is None:
        raise AppError(ErrorCode.INTERNAL_ERROR, "UnitOfWork required for API keys.")
    return await authenticate_api_key_token(creds[1], settings=settings, uow=uow)


def enforce_scopes(principal: AuthPrincipal, required: Iterable[str]) -> None:
    """Raise 403 AUTH_FORBIDDEN if principal lacks any required scope."""
    if missing := principal.missing_scopes(required):
        msg = f"Missing scope(s): {', '.join(missing)}."
        d = {"missing_scopes": missing}
        raise AppError(ErrorCode.AUTH_FORBIDDEN, msg, details=d)


async def require_auth(
    request: Request,
    settings: Annotated[Settings, Depends(get_app_settings)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> AuthPrincipal:
    """FastAPI dependency returning authenticated principal or raising 401."""
    if isinstance(cached := getattr(request.state, "auth", None), AuthPrincipal):
        return cached
    h, c, cfg, db = request.headers, request.cookies, settings, uow
    p = await authenticate_credentials(headers=h, cookies=c, settings=cfg, uow=db)
    request.state.auth = p
    return p


def require_scopes(*required: str) -> Callable[..., Awaitable[AuthPrincipal]]:
    """Build FastAPI dependency enforcing required scopes on AuthPrincipal."""

    async def _dep(p: Annotated[AuthPrincipal, Depends(require_auth)]) -> AuthPrincipal:
        enforce_scopes(p, required)
        return p

    return _dep


class AuthMiddleware:
    """Pure ASGI middleware verifying JWT/API keys and optional scopes."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        settings: Settings | None = None,
        uow_factory: Callable[[], Any] | None = None,
        required_scopes: tuple[str, ...] = (),
        public_paths: frozenset[str] = frozenset({"/health", "/ready"}),
        optional: bool = False,
    ) -> None:
        self.app, self._settings, self._uow_factory = app, settings, uow_factory
        self._scopes, self._public, self._opt = required_scopes, public_paths, optional

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        hdrs = {k.decode().lower(): v.decode() for k, v in scope.get("headers", ())}
        raw = (i.split("=", 1) for i in hdrs.get("cookie", "").split(";") if "=" in i)
        cookies = {k.strip(): v.strip() for k, v in raw}
        cfg = self._settings or get_app_settings()
        skip = str(scope.get("path", "")) in self._public or self._opt
        try:
            p = await self._resolve(hdrs, cookies, cfg, skip)
            if p is not None and self._scopes:
                enforce_scopes(p, self._scopes)
            scope.setdefault("state", {})["auth"] = p
        except AppError as exc:
            rid = scope.get("state", {}).get("request_id")
            st, payload = app_error_to_payload(exc, request_id=rid)
            body = json.dumps(payload).encode()
            cl = str(len(body)).encode()
            hs = [(b"content-type", b"application/json"), (b"content-length", cl)]
            await send({"type": "http.response.start", "status": st, "headers": hs})
            await send({"type": "http.response.body", "body": body, "more_body": False})
            return
        await self.app(scope, receive, send)

    async def _resolve(
        self, h: dict[str, str], ck: dict[str, str], cfg: Settings, skip: bool
    ) -> AuthPrincipal | None:
        if skip and extract_credentials(h, ck) is None:
            return _DEV if is_dev_auth_bypass_allowed(cfg) else None
        if self._uow_factory is not None:
            async with self._uow_factory() as uow:
                return await authenticate_credentials(
                    headers=h, cookies=ck, settings=cfg, uow=uow
                )
        return await authenticate_credentials(headers=h, cookies=ck, settings=cfg)
